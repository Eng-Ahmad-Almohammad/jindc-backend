"""Service layer for workflow execution and content versioning."""

from __future__ import annotations

import logging
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.db import models, transaction
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import ValidationError

from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from content.models import ContentNode, Governorate, MainPage, SectionMetadata, TopicMetadata
from identity.models import User
from kpi.models import KPI, KPIPlacement, KPIWithTrends, KPIWithTrendsPlacement
from notifications.models import NotificationType
from notifications.services import create_bulk_notifications, create_notification
from superset_integration.models import Dashboard, Dataset
from workflow.models import (
    Action,
    ActionAuditTypeChoices,
    ActionExecution,
    ActionStatusChoices,
    ActionTypeChoices,
    Step,
    StepExecution,
    StepExecutionStatusChoices,
    WorkflowAudit,
    WorkflowExecutionStatusChoices,
    WorkflowInstance,
)
from workflow.utils import (
    check_active_workflow_in_version_chain,
    get_latest_published_versions,
    get_workflow_for_content_node,
    get_workflow_for_model,
    get_workflow_instance_for_content,
    has_newer_unarchived_version_in_chain,
)

logger = logging.getLogger(__name__)


_CONTENT_TYPE_TO_AUDIT_MODULE: dict[str, str] = {
    "kpi": AuditModuleChoices.KPI,
    "kpiwithtrends": AuditModuleChoices.KPI_WITH_TRENDS,
    "governoratekpi": AuditModuleChoices.GOVERNORATE_KPI,
    "contentnode": "",  # resolved dynamically by node type
    "dataset": AuditModuleChoices.DATASET,
    "dashboard": AuditModuleChoices.DASHBOARD,
    "researcherapplication": AuditModuleChoices.RESEARCHER_APPLICATION,
    "requestdataapplication": AuditModuleChoices.REQUEST_DATA_APPLICATIONS,
    "externalentityexcelapplication": AuditModuleChoices.EXTERNAL_ENTITY_EXCEL_APPLICATION,
}

_CONTENT_NODE_TYPE_TO_AUDIT_MODULE: dict[str, str] = {
    "topic": AuditModuleChoices.TOPIC,
    "section": AuditModuleChoices.SECTION,
    "folder": AuditModuleChoices.FOLDER,
}


def _resolve_audit_module(content_object: Any) -> str:
    """Return the AuditModuleChoices value for a content object."""
    try:
        model_name = type(content_object).__name__.lower()
        module = _CONTENT_TYPE_TO_AUDIT_MODULE.get(model_name)
        if module == "" and hasattr(content_object, "type"):
            return _CONTENT_NODE_TYPE_TO_AUDIT_MODULE.get(
                content_object.type,
                AuditModuleChoices.WORKFLOW_ACTIONS,
            )
        return module or AuditModuleChoices.WORKFLOW_ACTIONS
    except Exception:
        logger.exception("Failed to resolve audit module for content object")
        return AuditModuleChoices.WORKFLOW_ACTIONS


def _create_workflow_notification(
    *,
    user: Any | None = None,
    users: list[User] | None = None,
    notification_type: str,
    workflow_instance: WorkflowInstance,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Create workflow notification without interrupting workflow flow.

    Can notify a single user or multiple users (bulk).
    If both user and users are provided, users takes precedence.
    """
    target_users: list[User] = []
    if users:
        target_users = [u for u in users if u and u.is_active]
    elif user and user.is_active:
        target_users = [user]

    if not target_users:
        return

    try:
        if len(target_users) == 1:
            create_notification(
                user=target_users[0],
                notification_type=notification_type,
                related_object=workflow_instance,
                metadata=metadata or {},
                template_context={"workflow_instance": workflow_instance},
            )
        else:
            create_bulk_notifications(
                users=target_users,
                notification_type=notification_type,
                related_object=workflow_instance,
                metadata=metadata or {},
                template_context={"workflow_instance": workflow_instance},
            )
    except Exception:  # noqa: BLE001
        logger.exception(
            "Failed to create workflow notification",
            extra={
                "event": "workflow.notification.create.failed",
                "workflow_instance_id": str(workflow_instance.id),
                "notification_type": notification_type,
                "target_users_count": len(target_users),
            },
        )


def _get_content_object_by_choice(
    content_type_choice: str,
    object_id: str,
) -> Any | None:
    """Resolve a content object by content type choice and object_id."""
    model_map: dict[str, type[Any]] = {
        "kpi": KPI,
        "kpiwithtrends": KPIWithTrends,
        "dataset": Dataset,
        "dashboard": Dashboard,
        "topic": ContentNode,
        "section": ContentNode,
        "folder": ContentNode,
    }

    model_class = model_map.get(content_type_choice)
    if not model_class:
        return None

    if model_class is ContentNode:
        return ContentNode.objects.filter(
            id=object_id,
            type=content_type_choice,
        ).first()

    return model_class.objects.filter(id=object_id).first()


def _get_workflow_for_content_object(content_object: Any) -> Any | None:
    """Resolve workflow for a content object based on its type."""
    if isinstance(content_object, ContentNode):
        return get_workflow_for_content_node(content_object)
    return get_workflow_for_model(content_object.__class__)


def _get_workflow_lock_holder_name(workflow_instance: WorkflowInstance) -> str | None:
    """Return human-readable user name for workflow lock holder."""
    lock_holder = workflow_instance.assigned_to or workflow_instance.submitted_by
    if not lock_holder:
        return None

    full_name = lock_holder.get_full_name()
    if full_name:
        return full_name
    return lock_holder.email or str(lock_holder.id)


def _raise_linear_evolution_error(workflow_instance: WorkflowInstance) -> None:
    """Raise a standardized validation error for version-chain workflow lock."""
    holder_name = _get_workflow_lock_holder_name(workflow_instance)
    holder_suffix = (
        _(" (held by {holder})").format(holder=holder_name) if holder_name else ""
    )

    raise ValidationError(
        {
            "detail": _(
                "Version [{version_id}] is currently [{status}]"
                "{holder_suffix}. You cannot submit a new version until "
                "the current review is resolved.",
            ).format(
                version_id=workflow_instance.object_id,
                status=workflow_instance.status.upper(),
                holder_suffix=holder_suffix,
            ),
            "code": "active_version_in_workflow",
            "blocking_version_id": str(workflow_instance.object_id),
            "blocking_status": workflow_instance.status,
            "assigned_to": holder_name,
        },
        code="active_version_in_workflow",
    )


def _auto_assign_current_step_when_single_reviewer(
    workflow_instance: WorkflowInstance,
    *,
    request: Any | None = None,
) -> WorkflowInstance:
    """Auto-assign current step when its role has exactly one active user."""
    current_step = workflow_instance.current_step
    if not current_step or not current_step.role_id:
        return workflow_instance

    if current_step.is_submitter_step:
        return workflow_instance

    reviewers = list(
        User.objects.filter(
            user_roles__role_id=current_step.role_id,
            is_active=True,
        )
        .distinct()
        .only("id"),
    )
    if len(reviewers) != 1:
        return workflow_instance

    reviewer = reviewers[0]
    if workflow_instance.assignment_status != "unassigned":
        return workflow_instance

    try:
        return claim_workflow_item(
            workflow_instance=workflow_instance,
            user=reviewer,
            request=request,
        )
    except ValidationError:
        logger.exception(
            "Workflow auto-assignment failed",
            extra={
                "event": "workflow.auto_assign.failed",
                "workflow_instance_id": str(workflow_instance.id),
                "current_step_execution_id": (
                    str(workflow_instance.current_step_id)
                    if workflow_instance.current_step_id
                    else None
                ),
                "reviewer_id": str(reviewer.id),
            },
        )
        return workflow_instance


def submit_content_to_workflow(  # noqa: C901
    content_object: Any,
    user: Any,
    request: Any | None = None,
) -> WorkflowInstance:
    """Submit content object to workflow and create execution records.

    If content is in submitter step (returned), resubmits it.
    Otherwise, creates a new workflow instance.
    """
    workflow = _get_workflow_for_content_object(content_object)
    if not workflow:
        logger.warning(
            "Workflow submit failed: no workflow mapping for content object",
            extra={
                "event": "workflow.submit.failed.workflow_not_configured",
                "content_type": content_object.__class__.__name__,
                "content_object_id": str(getattr(content_object, "id", "")),
            },
        )
        raise ValidationError(
            _("No workflow mapping found for content type."),
            code="workflow_not_configured",
        )
    if not workflow.active:
        logger.warning(
            "Workflow submit failed: workflow is inactive",
            extra={
                "event": "workflow.submit.failed.workflow_inactive",
                "workflow_id": str(workflow.id),
                "content_object_id": str(getattr(content_object, "id", "")),
            },
        )
        raise ValidationError(
            _("Workflow is inactive."),
            code="workflow_inactive",
        )
    existing_instance = get_workflow_instance_for_content(
        content_object.__class__,
        str(content_object.id),
    )
    content_type = ContentType.objects.get_for_model(content_object.__class__)
    # Check if existing instance is in submitter step (can be resubmitted)
    if existing_instance:
        if (
            existing_instance.current_step
            and existing_instance.current_step.is_submitter_step
            # and existing_instance.submitted_by_id == user.id
        ):
            blocking_instance = check_active_workflow_in_version_chain(
                content_object,
                exclude_instance_id=str(existing_instance.id),
            )
            if blocking_instance:
                _raise_linear_evolution_error(blocking_instance)

            # Resubmit: reset to initial step
            return resubmit_from_submitter(existing_instance, user)
        else:
            # Existing instance in other state - cannot submit
            logger.warning(
                "Workflow submit failed: duplicate workflow instance",
                extra={
                    "event": "workflow.submit.failed.duplicate_instance",
                    "existing_workflow_instance_id": str(existing_instance.id),
                    "content_object_id": str(content_object.id),
                },
            )
            raise ValidationError(
                _("Workflow instance already exists for this content."),
                code="duplicate_workflow_instance",
            )

    blocking_instance = check_active_workflow_in_version_chain(content_object)
    if blocking_instance:
        _raise_linear_evolution_error(blocking_instance)

    initial_step = workflow.steps.filter(is_initial=True).first()
    if not initial_step:
        logger.warning(
            "Workflow submit failed: initial step missing",
            extra={
                "event": "workflow.submit.failed.no_initial_step",
                "workflow_id": str(workflow.id),
            },
        )
        raise ValidationError(
            _("Workflow has no initial step."),
            code="no_initial_step",
        )

    workflow_instance = WorkflowInstance.objects.create(
        content_type=content_type,
        object_id=str(content_object.id),
        workflow=workflow,
        workflow_version=workflow.version,
        status=WorkflowExecutionStatusChoices.SUBMITTED,
        submitted_by=user,
        submitted_at=timezone.now(),
    )

    ordered_steps = list(
        workflow.steps.order_by("-is_initial", "id"),
    )
    initial_step_execution = None
    step_execution_map = (
        {}
    )  # Map step -> step_execution for finding next_step_execution

    # Create StepExecution records
    for index, step in enumerate(ordered_steps, start=1):
        resolved_role = step.role
        # Dynamic role resolution for RequestDataApplication
        resolved_role = _resolve_role_for_step(content_object, step, resolved_role)
        step_execution = StepExecution.objects.create(
            workflow_instance=workflow_instance,
            step=step,
            step_name_ar=step.name_ar,
            step_name_en=step.name_en,
            role=resolved_role,
            is_initial=step.is_initial,
            step_order=index,
            status=(
                StepExecutionStatusChoices.IN_PROGRESS
                if step.is_initial
                else StepExecutionStatusChoices.PENDING
            ),
            started_at=timezone.now() if step.is_initial else None,
        )
        step_execution_map[step] = step_execution
        if step.is_initial:
            initial_step_execution = step_execution

    # Create ActionExecution records (frozen snapshots of actions)
    for step, step_execution in step_execution_map.items():
        actions = Action.objects.filter(step=step)
        for action in actions:
            # Find the next_step_execution if action has a next_step
            next_step_execution = None
            if action.next_step:
                next_step_execution = step_execution_map.get(action.next_step)

            ActionExecution.objects.create(
                workflow=workflow_instance,
                step=step_execution,
                action=action,
                action_name_en=action.name_en,
                action_name_ar=action.name_ar,
                action_type=action.action_type,
                action_status=action.status,
                next_step=next_step_execution,
            )

    # Set current_step to the initial StepExecution
    workflow_instance.current_step = initial_step_execution
    workflow_instance.save()

    WorkflowAudit.objects.create(
        workflow_instance=workflow_instance,
        action_type=ActionAuditTypeChoices.WORKFLOW_STARTED,
        target_step=initial_step_execution,
        actor=user,
        additional_data={
            "content_type": content_type.model,
            "object_id": str(content_object.id),
        },
    )

    audit_log(
        actor=user,
        action="workflow_started",
        module=_resolve_audit_module(content_object),
        request=request,
        content_object=content_object,
        data_after=build_audit_snapshot(content_object),
    )
    workflow_instance = _auto_assign_current_step_when_single_reviewer(
        workflow_instance,
        request=request,
    )
    # Notify the submitter that their request was submitted successfully
    _create_workflow_notification(
        user=user,
        notification_type=NotificationType.WORKFLOW_SUBMITTED,
        workflow_instance=workflow_instance,
        metadata={"workflow_status": workflow_instance.status},
    )

    # Notify all users who have the role required for the initial step
    if initial_step and initial_step.role:
        users_with_role = User.objects.filter(
            user_roles__role=initial_step.role,
            is_active=True,
        ).distinct()
        _create_workflow_notification(
            users=list(users_with_role),
            notification_type=NotificationType.WORKFLOW_READY_FOR_REVIEW,
            workflow_instance=workflow_instance,
            metadata={"workflow_status": workflow_instance.status},
        )

    logger.info(
        "Workflow submitted successfully",
        extra={
            "event": "workflow.submit.succeeded",
            "workflow_instance_id": str(workflow_instance.id),
            "workflow_id": str(workflow.id),
            "content_object_id": str(content_object.id),
            "submitted_by": str(user.id),
            "initial_step_execution_id": (
                str(initial_step_execution.id) if initial_step_execution else None
            ),
        },
    )
    return workflow_instance


def get_review_pool(user: Any, step: Step | None = None) -> Any:
    """Get review pool for a user based on their roles and step assignments.

    Uses StepExecution (frozen snapshots) instead of Step to ensure
    workflow versioning is respected - users see applications based on
    the role that was assigned to the step at submission time, not the
    current step definition.
    """
    role_ids = list(
        user.user_roles.values_list("role_id", flat=True),
    )
    if not role_ids:
        return WorkflowInstance.objects.none()

    # Filter StepExecution by frozen role (not current Step definition)
    # This ensures workflow versioning is respected
    # Note: Submitter steps are already assigned, so they won't appear in the pool
    step_execution_queryset = StepExecution.objects.filter(
        role_id__in=role_ids,
        status=StepExecutionStatusChoices.IN_PROGRESS,  # Current step
        is_submitter_step=False,  # Exclude submitter steps (they're already assigned)
    )

    if step:
        step_execution_queryset = step_execution_queryset.filter(step=step)

    # Get WorkflowInstances from StepExecutions
    workflow_instance_ids = step_execution_queryset.values_list(
        "workflow_instance_id",
        flat=True,
    )

    return (
        WorkflowInstance.objects.filter(
            id__in=workflow_instance_ids,
            status__in=[
                WorkflowExecutionStatusChoices.SUBMITTED,
                WorkflowExecutionStatusChoices.ACTIVE,
            ],
        )
        .filter(
            models.Q(assigned_to__isnull=True),
        )
        .order_by("priority", "-last_activity")
    )


def get_assigned_applications(user: Any) -> Any:
    """Get applications assigned to the current user."""
    return WorkflowInstance.objects.filter(
        assigned_to=user,
        assignment_status="assigned",
        status__in=[
            WorkflowExecutionStatusChoices.SUBMITTED,
            WorkflowExecutionStatusChoices.ACTIVE,
        ],
    ).order_by("priority", "-last_activity")


def get_available_actions(workflow_instance: WorkflowInstance) -> Any:
    """Get available actions for the current step of a workflow instance.

    Returns frozen ActionExecution snapshots, not live Action objects.
    For submitter steps, returns empty queryset (submitter can resubmit via separate endpoint).
    """
    if not workflow_instance.current_step_id:
        return ActionExecution.objects.none()

    # Submitter steps don't have ActionExecution records (they're special)
    if (
        workflow_instance.current_step
        and workflow_instance.current_step.is_submitter_step
    ):
        return ActionExecution.objects.none()

    return ActionExecution.objects.filter(
        workflow=workflow_instance,
        step=workflow_instance.current_step,
    ).order_by("created_at")


@transaction.atomic
def unclaim_workflow_item(
    workflow_instance: WorkflowInstance,
    user: Any,
    request: Any | None = None,
) -> WorkflowInstance:
    """Unclaim a workflow instance, returning it to the pool."""
    if workflow_instance.assignment_status != "assigned":
        logger.warning(
            "Workflow unclaim failed: instance not assigned",
            extra={
                "event": "workflow.unclaim.failed.not_assigned",
                "workflow_instance_id": str(workflow_instance.id),
                "actor_id": str(user.id),
            },
        )
        raise ValidationError(
            _("Workflow instance is not assigned."),
            code="not_assigned",
        )

    if workflow_instance.assigned_to_id != user.id:
        logger.warning(
            "Workflow unclaim failed: actor is not assigned reviewer",
            extra={
                "event": "workflow.unclaim.failed.not_assigned_reviewer",
                "workflow_instance_id": str(workflow_instance.id),
                "actor_id": str(user.id),
                "assigned_to_id": (
                    str(workflow_instance.assigned_to_id)
                    if workflow_instance.assigned_to_id
                    else None
                ),
            },
        )
        raise ValidationError(
            _("Only the assigned reviewer can unclaim."),
            code="not_assigned_reviewer",
        )

    if workflow_instance.status not in [
        WorkflowExecutionStatusChoices.SUBMITTED,
        WorkflowExecutionStatusChoices.ACTIVE,
    ]:
        logger.warning(
            "Workflow unclaim failed: invalid workflow status",
            extra={
                "event": "workflow.unclaim.failed.invalid_status",
                "workflow_instance_id": str(workflow_instance.id),
                "status": workflow_instance.status,
            },
        )
        raise ValidationError(
            _("Cannot unclaim a completed workflow instance."),
            code="cannot_unclaim",
        )

    workflow_instance.reset_assignment()

    StepExecution.objects.filter(
        workflow_instance=workflow_instance,
        id=workflow_instance.current_step_id,
    ).update(assigned_to=None)

    WorkflowAudit.objects.create(
        workflow_instance=workflow_instance,
        action_type=ActionAuditTypeChoices.RELEASED,
        target_step=workflow_instance.current_step,
        actor=user,
        additional_data={"released_by": str(user.id)},
    )

    audit_log(
        actor=user,
        action="released",
        module=AuditModuleChoices.WORKFLOW_ACTIONS,
        request=request,
        content_object=workflow_instance.content_object,
        data_before={"assigned_to": str(user.id)},
        data_after={"assigned_to": None},
    )

    logger.info(
        "Workflow unclaimed successfully",
        extra={
            "event": "workflow.unclaim.succeeded",
            "workflow_instance_id": str(workflow_instance.id),
            "actor_id": str(user.id),
        },
    )
    return workflow_instance


@transaction.atomic
def claim_workflow_item(
    workflow_instance: WorkflowInstance,
    user: Any,
    request: Any | None = None,
) -> WorkflowInstance:
    """Claim a workflow instance for review."""
    if workflow_instance.assignment_status != "unassigned":
        logger.warning(
            "Workflow claim failed: instance already assigned",
            extra={
                "event": "workflow.claim.failed.already_assigned",
                "workflow_instance_id": str(workflow_instance.id),
                "actor_id": str(user.id),
            },
        )
        raise ValidationError(
            _("Workflow instance is already assigned."),
            code="already_assigned",
        )

    # Check if user can claim this step
    # For submitter steps, check if user is the submitter
    # For regular steps, check if user has the required role
    if (
        workflow_instance.current_step
        and workflow_instance.current_step.is_submitter_step
    ):
        if (
            workflow_instance.submitted_by_id
            and workflow_instance.submitted_by_id != user.id
        ):
            logger.warning(
                "Workflow claim failed: actor is not submitter for submitter step",
                extra={
                    "event": "workflow.claim.failed.not_submitter",
                    "workflow_instance_id": str(workflow_instance.id),
                    "actor_id": str(user.id),
                    "submitted_by_id": (
                        str(workflow_instance.submitted_by_id)
                        if workflow_instance.submitted_by_id
                        else None
                    ),
                },
            )
            raise ValidationError(
                _("Only the submitter can claim this item."),
                code="not_submitter",
            )
    else:
        role_ids = list(
            user.user_roles.values_list("role_id", flat=True),
        )
        if (
            not workflow_instance.current_step
            or workflow_instance.current_step.role_id not in role_ids
        ):
            logger.warning(
                "Workflow claim failed: actor lacks required role",
                extra={
                    "event": "workflow.claim.failed.insufficient_role",
                    "workflow_instance_id": str(workflow_instance.id),
                    "actor_id": str(user.id),
                    "required_role_id": (
                        str(workflow_instance.current_step.role_id)
                        if workflow_instance.current_step
                        and workflow_instance.current_step.role_id
                        else None
                    ),
                },
            )
            raise ValidationError(
                _("User does not have the required role for this step."),
                code="insufficient_role",
            )

    workflow_instance.assigned_to = user
    workflow_instance.assigned_at = timezone.now()
    workflow_instance.assignment_status = "assigned"
    if workflow_instance.status == WorkflowExecutionStatusChoices.SUBMITTED:
        workflow_instance.status = WorkflowExecutionStatusChoices.ACTIVE
    workflow_instance.save()

    StepExecution.objects.filter(
        workflow_instance=workflow_instance,
        id=workflow_instance.current_step_id,
    ).update(assigned_to=user)

    WorkflowAudit.objects.create(
        workflow_instance=workflow_instance,
        action_type=ActionAuditTypeChoices.ASSIGNED,
        target_step=workflow_instance.current_step,
        actor=user,
        additional_data={"assigned_to": str(user.id)},
    )

    audit_log(
        actor=user,
        action="assigned",
        module=AuditModuleChoices.WORKFLOW_ACTIONS,
        request=request,
        content_object=workflow_instance.content_object,
        data_before={"assigned_to": None},
        data_after={"assigned_to": str(user.id)},
    )

    # _create_workflow_notification(
    #     user=user,
    #     notification_type=NotificationType.WORKFLOW_ASSIGNED,
    #     workflow_instance=workflow_instance,
    #     metadata={"workflow_status": workflow_instance.status},
    # )

    logger.info(
        "Workflow claimed successfully",
        extra={
            "event": "workflow.claim.succeeded",
            "workflow_instance_id": str(workflow_instance.id),
            "actor_id": str(user.id),
            "new_status": workflow_instance.status,
        },
    )
    return workflow_instance


def _handle_return_to_submitter(
    workflow_instance: WorkflowInstance,
    current_execution: StepExecution,
    user: Any,
    notes: str | None,
) -> None:
    """Handle returning workflow to submitter with notes.

    Marks workflow as draft so submitter can see it in their content list.
    Does NOT assign to submitter (no pool/assigned view needed).
    """
    # Mark current step as completed
    current_execution.status = StepExecutionStatusChoices.COMPLETED
    current_execution.completed_at = timezone.now()
    current_execution.save()

    # Create or get submitter StepExecution
    submitter_execution, created = StepExecution.objects.get_or_create(
        workflow_instance=workflow_instance,
        step=None,
        is_submitter_step=True,
        defaults={
            "step_name_en": "Returned to Submitter",
            "step_name_ar": "تم إرجاعه إلى المقدم",
            "role": None,
            "is_initial": False,
            "step_order": 999,  # High order to place it after regular steps
            "status": StepExecutionStatusChoices.COMPLETED,  # Completed, not IN_PROGRESS
            "started_at": timezone.now(),
            "completed_at": timezone.now(),  # Mark as completed immediately
            "assigned_to": None,  # Don't assign
        },
    )

    if not created:
        # Update existing submitter step
        submitter_execution.status = StepExecutionStatusChoices.COMPLETED
        submitter_execution.completed_at = timezone.now()
        submitter_execution.assigned_to = None  # Don't assign
        submitter_execution.save()

    # Set workflow to draft status (not assigned)
    workflow_instance.current_step = submitter_execution
    workflow_instance.status = WorkflowExecutionStatusChoices.DRAFT  # Draft, not ACTIVE
    workflow_instance.reset_assignment()  # Unassign
    workflow_instance.save()

    _create_workflow_notification(
        user=workflow_instance.submitted_by,
        notification_type=NotificationType.WORKFLOW_RETURNED,
        workflow_instance=workflow_instance,
        metadata={"workflow_status": workflow_instance.status, "notes": notes or ""},
    )


@transaction.atomic
def resubmit_from_submitter(
    workflow_instance: WorkflowInstance,
    user: Any,
) -> WorkflowInstance:
    """Resubmit workflow from submitter step, restarting from initial step.

    This is called when submitter fixes issues and wants to resubmit.
    """
    if (
        not workflow_instance.current_step
        or not workflow_instance.current_step.is_submitter_step
    ):
        logger.warning(
            "Workflow resubmit failed: not in submitter step",
            extra={
                "event": "workflow.resubmit.failed.not_in_submitter_step",
                "workflow_instance_id": str(workflow_instance.id),
                "actor_id": str(user.id),
            },
        )
        raise ValidationError(
            _("Workflow is not in submitter step. Cannot resubmit."),
            code="not_in_submitter_step",
        )

    # if workflow_instance.submitted_by_id != user.id:
    #     raise ValidationError(
    #         _("Only the submitter can resubmit this workflow."),
    #         code="not_submitter",
    #     )

    # Mark submitter step as completed
    submitter_execution = workflow_instance.current_step
    submitter_execution.status = StepExecutionStatusChoices.COMPLETED
    submitter_execution.completed_at = timezone.now()
    submitter_execution.save()

    # Find initial step execution
    initial_step_execution = StepExecution.objects.filter(
        workflow_instance=workflow_instance,
        is_initial=True,
    ).first()

    if not initial_step_execution:
        logger.warning(
            "Workflow resubmit failed: initial step execution missing",
            extra={
                "event": "workflow.resubmit.failed.initial_step_not_found",
                "workflow_instance_id": str(workflow_instance.id),
                "actor_id": str(user.id),
            },
        )
        raise ValidationError(
            _("Initial step execution not found. Cannot resubmit."),
            code="initial_step_not_found",
        )

    # Reset to initial step
    initial_step_execution.status = StepExecutionStatusChoices.IN_PROGRESS
    initial_step_execution.started_at = timezone.now()
    initial_step_execution.completed_at = None
    initial_step_execution.assigned_to = None
    initial_step_execution.save()

    # Reset workflow instance
    workflow_instance.current_step = initial_step_execution
    workflow_instance.status = WorkflowExecutionStatusChoices.SUBMITTED
    workflow_instance.reset_assignment()
    workflow_instance.save()
    workflow_instance = _auto_assign_current_step_when_single_reviewer(
        workflow_instance,
    )

    # Create audit log
    WorkflowAudit.objects.create(
        workflow_instance=workflow_instance,
        action_type=ActionAuditTypeChoices.STEP_COMPLETED,
        target_step=initial_step_execution,
        actor=user,
        additional_data={
            "action": "resubmitted",
            "from_step": "submitter",
            "to_step": "initial",
        },
    )

    # Notify the submitter that their request was resubmitted successfully
    _create_workflow_notification(
        user=user,
        notification_type=NotificationType.WORKFLOW_SUBMITTED,
        workflow_instance=workflow_instance,
        metadata={"workflow_status": workflow_instance.status},
    )

    # Notify all users who have the role required for the initial step
    # Get the initial step from the StepExecution's step field, or fallback to workflow
    initial_step = getattr(initial_step_execution, "step", None)
    if not initial_step:
        # Fallback: get initial step from workflow
        initial_step = workflow_instance.workflow.steps.filter(is_initial=True).first()

    if initial_step and initial_step.role:
        users_with_role = User.objects.filter(
            user_roles__role=initial_step.role,
            is_active=True,
        ).distinct()
        _create_workflow_notification(
            users=list(users_with_role),
            notification_type=NotificationType.WORKFLOW_READY_FOR_REVIEW,
            workflow_instance=workflow_instance,
            metadata={"workflow_status": workflow_instance.status},
        )

    logger.info(
        "Workflow resubmitted successfully",
        extra={
            "event": "workflow.resubmit.succeeded",
            "workflow_instance_id": str(workflow_instance.id),
            "actor_id": str(user.id),
            "initial_step_execution_id": str(initial_step_execution.id),
        },
    )
    return workflow_instance


# ---------------------------------------------------------------------------
# Request-data-application helpers for dynamic role resolution & payloads
# ---------------------------------------------------------------------------

_DIRECTORATE_MANAGER_STEP_NAMES = frozenset(
    {
        "Directorate Manager Review",
        "Directorate Manager Final Review",
    },
)
_DEPARTMENT_MANAGER_STEP_NAME = "Department Manager Review"

# External Entity Excel workflow (distinct step titles; avoids request-data collisions)
_EEE_LIAISON_STEP = "External Entity Excel Liaison Officer Review"
_EEE_DATA_AUDITOR_STEP = "External Entity Excel Data Auditor Review"
_EEE_DM_STEP = "External Entity Excel Directorate Manager Review"


def _resolve_role_for_step(content_object: Any, step: Step, default_role: Any) -> Any:
    """Return the resolved role for a step, applying dynamic rules per application type."""
    from applications.models import ExternalEntityExcelApplication, RequestDataApplication

    if isinstance(content_object, ExternalEntityExcelApplication):
        step_name = step.name_en
        if step_name == _EEE_LIAISON_STEP:
            return content_object.liaison_officer_role
        if step_name == _EEE_DATA_AUDITOR_STEP:
            role = _resolve_data_auditor_role(content_object.directorate)
            return role or default_role
        if step_name == _EEE_DM_STEP:
            role = _resolve_directorate_manager_role(content_object.directorate)
            return role or default_role
        return default_role

    if not isinstance(content_object, RequestDataApplication):
        return default_role
    step_name = step.name_en
    if step_name in _DIRECTORATE_MANAGER_STEP_NAMES:
        role = _resolve_directorate_manager_role(content_object.directorate)
        return role or default_role
    # Department Manager step stays with placeholder; resolved when
    # Directorate Manager approves with department_id.
    return default_role


def _resolve_directorate_manager_role(directorate: Any) -> Any:
    """Return the manager Role for a Directorate (name starts with 'Directorate Manager of ')."""
    return directorate.roles.filter(name__startswith="Directorate Manager of ").first()


def _resolve_data_auditor_role(directorate: Any) -> Any:
    """Return the data auditor Role for a Directorate ('Data Auditor of …')."""
    return directorate.roles.filter(name__startswith="Data Auditor of ").first()


def _resolve_department_manager_role(department: Any) -> Any:
    """Return the manager Role for a Department (name starts with 'Department Manager of ')."""
    return department.roles.filter(name__startswith="Department Manager of ").first()


def _set_directorate_roles_on_step_executions(
    workflow_instance: WorkflowInstance,
    directorate: Any,
) -> None:
    """Update role on all directorate-manager StepExecutions for this instance."""
    role = _resolve_directorate_manager_role(directorate)
    if not role:
        return
    StepExecution.objects.filter(
        workflow_instance=workflow_instance,
        step__name_en__in=_DIRECTORATE_MANAGER_STEP_NAMES,
    ).update(role=role)


def _apply_request_data_payload(  # noqa: C901
    workflow_instance: WorkflowInstance,
    current_execution: StepExecution,
    next_execution: StepExecution,
    payload: dict | None,
) -> None:
    """Process step-specific payload for request-data-application transitions.

    Handles:
    - Technical Assistant → Directorate Manager: optional directorate_id change
    - Directorate Manager → Department Manager: required department_id
    - Department Manager → Directorate Manager Final: optional output_text + attachments
    """
    from applications.models import (
        Department,
        Directorate,
        RequestDataApplication,
        RequestDataApplicationOutput,
        RequestDataApplicationOutputAttachment,
    )

    content_object = workflow_instance.content_object
    if not isinstance(content_object, RequestDataApplication):
        return

    payload = payload or {}
    current_step_name = current_execution.step_name_en or (
        current_execution.step.name_en if current_execution.step else ""
    )
    next_step_name = next_execution.step_name_en or (
        next_execution.step.name_en if next_execution.step else ""
    )

    # Technical Assistant approves with optional directorate change
    if (
        current_step_name == "Technical Assistant Review"
        and next_step_name in _DIRECTORATE_MANAGER_STEP_NAMES
        and payload.get("directorate_id")
    ):

        try:
            new_directorate = Directorate.objects.get(
                id=payload["directorate_id"],
                is_active=True,
            )
        except Directorate.DoesNotExist:
            raise ValidationError(
                _("Selected directorate does not exist or is inactive."),
                code="invalid_directorate",
            )
        content_object.directorate = new_directorate
        content_object.save(update_fields=["directorate_id", "updated_at"])
        _set_directorate_roles_on_step_executions(workflow_instance, new_directorate)

    # Directorate Manager approves → Department Manager: department_id required
    if (
        current_step_name == "Directorate Manager Review"
        and next_step_name == _DEPARTMENT_MANAGER_STEP_NAME
    ):
        dept_id = payload.get("department_id")
        if not dept_id:
            raise ValidationError(
                _(
                    "department_id is required when approving to the Department Manager step.",
                ),
                code="department_id_required",
            )
        try:
            department = Department.objects.get(
                id=dept_id,
                directorate=content_object.directorate,
                is_active=True,
            )
        except Department.DoesNotExist:
            raise ValidationError(
                _(
                    "Selected department does not exist, is inactive, "
                    "or does not belong to the application's directorate.",
                ),
                code="invalid_department",
            )
        content_object.department = department
        content_object.save(update_fields=["department_id", "updated_at"])

        dept_role = _resolve_department_manager_role(department)
        if not dept_role:
            raise ValidationError(
                _(
                    "The selected department has no manager role configured. "
                    "Cannot assign the Department Manager step.",
                ),
                code="department_manager_role_missing",
            )
        next_execution.role = dept_role
        next_execution.save(update_fields=["role_id"])

    # Department Manager approves → Directorate Manager Final: optional output
    if (
        current_step_name == _DEPARTMENT_MANAGER_STEP_NAME
        and next_step_name == "Directorate Manager Final Review"
    ):
        from workflow.serializers import RequestDataOutputPayloadSerializer

        output_payload = {
            "output_text": payload.get("output_text", ""),
            "output_attachments": payload.get("output_attachments", []),
        }
        if output_payload["output_text"] or output_payload["output_attachments"]:
            output_serializer = RequestDataOutputPayloadSerializer(data=output_payload)
            output_serializer.is_valid(raise_exception=True)
            output_text = output_serializer.validated_data.get("output_text", "")
            output_attachments = output_serializer.validated_data.get(
                "output_attachments",
                [],
            )
            output, _created = RequestDataApplicationOutput.objects.update_or_create(
                application=content_object,
                defaults={"output_text": output_text},
            )
            # Keep attachments in sync only when attachments are explicitly provided.
            if "output_attachments" in payload:
                RequestDataApplicationOutputAttachment.objects.filter(
                    output=output,
                ).delete()
                for uploaded_file in output_attachments:
                    RequestDataApplicationOutputAttachment.objects.create(
                        output=output,
                        file=uploaded_file,
                    )


_EEE_FILLED_FILES_MAX_TOTAL_BYTES = 100 * 1024 * 1024


def _apply_external_entity_excel_payload(
    workflow_instance: WorkflowInstance,
    current_execution: StepExecution,
    next_execution: StepExecution,
    payload: dict | None,
) -> None:
    """Persist liaison filled Excel files when leaving the liaison officer step."""
    from applications.models import ExternalEntityExcelApplication, ExternalEntityExcelFilledFile

    content_object = workflow_instance.content_object
    if not isinstance(content_object, ExternalEntityExcelApplication):
        return

    payload = payload or {}
    current_step_name = current_execution.step_name_en or (
        current_execution.step.name_en if current_execution.step else ""
    )
    next_step_name = next_execution.step_name_en or (
        next_execution.step.name_en if next_execution.step else ""
    )

    if (
        current_step_name == _EEE_LIAISON_STEP
        and next_step_name == _EEE_DATA_AUDITOR_STEP
    ):
        filled = payload.get("filled_excel_files") or []
        if not filled:
            raise ValidationError(
                _(
                    "At least one filled Excel file is required to approve this step.",
                ),
                code="filled_excel_files_required",
            )
        total = 0
        for f in filled:
            total += getattr(f, "size", 0) or 0
        if total > _EEE_FILLED_FILES_MAX_TOTAL_BYTES:
            raise ValidationError(
                _("Total size of filled Excel files must not exceed 100 MB."),
                code="filled_excel_files_total_size",
            )
        ExternalEntityExcelFilledFile.objects.filter(
            application=content_object,
        ).delete()
        for uploaded in filled:
            ExternalEntityExcelFilledFile.objects.create(
                application=content_object,
                file=uploaded,
            )


@transaction.atomic
def take_workflow_action(  # noqa: C901
    workflow_instance: WorkflowInstance,
    action_id: str,
    user: Any,
    notes: str | None = None,
    payload: dict | None = None,
    request: Any | None = None,
) -> WorkflowInstance:
    """Execute an action for a workflow instance.

    Args:
        workflow_instance: The workflow instance to execute action on
        action_id: ActionExecution ID (frozen snapshot), not Action ID
        user: User taking the action
        notes: Optional notes for the action
        payload: Optional dict with step-specific data (directorate_id,
                 department_id, output_text, output_attachments)
        request: Optional HTTP request for audit trail IP/user-agent capture

    Returns:
        Updated workflow instance
    """
    if workflow_instance.assigned_to_id != user.id:
        logger.warning(
            "Workflow action failed: actor is not assigned reviewer",
            extra={
                "event": "workflow.action.failed.not_assigned_reviewer",
                "workflow_instance_id": str(workflow_instance.id),
                "action_execution_id": str(action_id),
                "actor_id": str(user.id),
            },
        )
        raise ValidationError(
            _("Only the assigned reviewer can take action."),
            code="not_assigned_reviewer",
        )

    # Get ActionExecution (frozen snapshot)
    action_execution = (
        ActionExecution.objects.filter(
            id=action_id,
            workflow=workflow_instance,
            step=workflow_instance.current_step,
        )
        .select_related("next_step", "next_step__role")
        .first()
    )

    if not action_execution:
        logger.warning(
            "Workflow action failed: action not found for current step",
            extra={
                "event": "workflow.action.failed.action_not_found",
                "workflow_instance_id": str(workflow_instance.id),
                "action_execution_id": str(action_id),
            },
        )
        raise ValidationError(
            _("Action not found for current step."),
            code="action_not_found",
        )

    current_execution = workflow_instance.current_step
    if not current_execution:
        logger.warning(
            "Workflow action failed: current step execution missing",
            extra={
                "event": "workflow.action.failed.step_execution_not_found",
                "workflow_instance_id": str(workflow_instance.id),
                "action_execution_id": str(action_id),
            },
        )
        raise ValidationError(
            _("Current step execution not found."),
            code="step_execution_not_found",
        )

    if (
        action_execution.action_type == ActionTypeChoices.STEP
        and action_execution.next_step
    ):
        next_execution = action_execution.next_step

        _apply_request_data_payload(
            workflow_instance,
            current_execution,
            next_execution,
            payload,
        )
        _apply_external_entity_excel_payload(
            workflow_instance,
            current_execution,
            next_execution,
            payload,
        )

        current_execution.status = StepExecutionStatusChoices.COMPLETED
        current_execution.completed_at = timezone.now()
        current_execution.save()

        next_execution.status = StepExecutionStatusChoices.IN_PROGRESS
        next_execution.started_at = timezone.now()
        next_execution.save()

        workflow_instance.current_step = next_execution
        workflow_instance.status = WorkflowExecutionStatusChoices.ACTIVE
        workflow_instance.reset_assignment()
        workflow_instance.save()
        workflow_instance = _auto_assign_current_step_when_single_reviewer(
            workflow_instance,
            request=request,
        )

        # Same as submit_workflow / resubmit: tell everyone with the next step's
        # role that an item is waiting in the review pool.
        if next_execution.role_id and not next_execution.is_submitter_step:
            users_with_role = User.objects.filter(
                user_roles__role_id=next_execution.role_id,
                is_active=True,
            ).distinct()
            _create_workflow_notification(
                users=list(users_with_role),
                notification_type=NotificationType.WORKFLOW_READY_FOR_REVIEW,
                workflow_instance=workflow_instance,
                metadata={"workflow_status": workflow_instance.status},
            )

    elif action_execution.action_type == ActionTypeChoices.RETURN_TO_SUBMITTER:
        _handle_return_to_submitter(workflow_instance, current_execution, user, notes)

    elif action_execution.action_type == ActionTypeChoices.COMPLETE_APPLICATION:
        current_execution.status = StepExecutionStatusChoices.COMPLETED
        current_execution.completed_at = timezone.now()
        current_execution.save()

        if action_execution.action_status == ActionStatusChoices.APPROVED:
            _validate_publish_uniqueness_for_content(workflow_instance.content_object)
            workflow_instance.status = WorkflowExecutionStatusChoices.COMPLETED
            workflow_instance.completed_at = timezone.now()
            workflow_instance.published_at = timezone.now()
            workflow_instance.reset_assignment()
            workflow_instance.save()
            publish_content_version(workflow_instance.content_object)
            _create_workflow_notification(
                user=workflow_instance.submitted_by,
                notification_type=NotificationType.WORKFLOW_APPROVED,
                workflow_instance=workflow_instance,
                metadata={"workflow_status": workflow_instance.status},
            )
        elif action_execution.action_status == ActionStatusChoices.REJECTED:
            # Rejection: close the application with REJECTED status
            workflow_instance.status = WorkflowExecutionStatusChoices.REJECTED
            workflow_instance.completed_at = timezone.now()
            workflow_instance.reset_assignment()
            workflow_instance.save()

            WorkflowAudit.objects.create(
                workflow_instance=workflow_instance,
                action_type=ActionAuditTypeChoices.STATUS_CHANGED,
                actor=user,
                target_step=current_execution,
                data_before={"status": WorkflowExecutionStatusChoices.ACTIVE},
                data_after={"status": WorkflowExecutionStatusChoices.REJECTED},
                notes=notes or "",
            )

            _create_workflow_notification(
                user=workflow_instance.submitted_by,
                notification_type=NotificationType.WORKFLOW_REJECTED,
                workflow_instance=workflow_instance,
                metadata={
                    "workflow_status": workflow_instance.status,
                    "notes": notes or "",
                },
            )
        else:
            workflow_instance.status = WorkflowExecutionStatusChoices.CANCELLED
            workflow_instance.completed_at = timezone.now()
            workflow_instance.reset_assignment()
            workflow_instance.save()
            _create_workflow_notification(
                user=workflow_instance.submitted_by,
                notification_type=NotificationType.WORKFLOW_CANCELLED,
                workflow_instance=workflow_instance,
                metadata={"workflow_status": workflow_instance.status},
            )
    else:
        logger.warning(
            "Workflow action failed: unsupported action type",
            extra={
                "event": "workflow.action.failed.unsupported_action_type",
                "workflow_instance_id": str(workflow_instance.id),
                "action_execution_id": str(action_execution.id),
                "action_type": action_execution.action_type,
            },
        )
        raise ValidationError(
            _("Unsupported action type."),
            code="unsupported_action_type",
        )

    WorkflowAudit.objects.create(
        workflow_instance=workflow_instance,
        action_type=ActionAuditTypeChoices.STEP_COMPLETED,
        target_step=workflow_instance.current_step,
        actor=user,
        action_execution=action_execution,
        notes=notes or "",
        additional_data={
            "action_id": (
                str(action_execution.action.id) if action_execution.action else None
            ),
        },
    )

    content_obj = workflow_instance.content_object
    audit_log(
        actor=user,
        action=f"step_completed:{action_execution.get_action_type_display()}",
        module=(
            _resolve_audit_module(content_obj)
            if content_obj
            else AuditModuleChoices.WORKFLOW_ACTIONS
        ),
        request=request,
        content_object=content_obj,
        result=(
            action_execution.get_action_status_display()
            if action_execution.action_status
            else "success"
        ),
        data_after={"status": workflow_instance.status},
        additional_data={
            "action_id": (
                str(action_execution.action.id) if action_execution.action else None
            ),
            "action_type": action_execution.action_type,
            "workflow_instance_id": str(workflow_instance.id),
        },
    )

    logger.info(
        "Workflow action executed successfully",
        extra={
            "event": "workflow.action.succeeded",
            "workflow_instance_id": str(workflow_instance.id),
            "action_execution_id": str(action_execution.id),
            "action_type": action_execution.action_type,
            "action_status": action_execution.action_status,
            "actor_id": str(user.id),
            "workflow_status": workflow_instance.status,
            "current_step_execution_id": (
                str(workflow_instance.current_step_id)
                if workflow_instance.current_step_id
                else None
            ),
        },
    )
    return workflow_instance


def _build_kpi_payload_from_instance(instance: KPI) -> dict[str, Any]:
    """Build a KPI payload from an existing instance."""
    from kpi.serializers import KPICreateUpdateSerializer

    payload: dict[str, Any] = {}
    for field_name in KPICreateUpdateSerializer.Meta.fields:
        if field_name == "placements":
            continue
        payload[field_name] = getattr(instance, field_name)
    return payload


def _build_kpi_placements_from_instance(instance: KPI) -> list[dict[str, Any]]:
    """Build placements payload from existing KPI placements."""
    placements_data: list[dict[str, Any]] = []
    main_ct = ContentType.objects.get_for_model(MainPage)
    gov_ct = ContentType.objects.get_for_model(Governorate)
    contentnode_ct = ContentType.objects.get_for_model(ContentNode)

    for placement in KPIPlacement.objects.filter(kpi=instance):
        if placement.content_type_id == main_ct.id:
            placements_data.append({"place": "main"})
        elif placement.content_type_id == gov_ct.id:
            placements_data.append({"place": "gov", "id": placement.object_id})
        elif placement.content_type_id == contentnode_ct.id:
            content_node = ContentNode.objects.filter(id=placement.object_id).first()
            if not content_node:
                continue
            placements_data.append(
                {"place": content_node.type, "id": placement.object_id},
            )
    return placements_data


@transaction.atomic
def create_kpi_version_for_update(
    instance: KPI,
    user: Any,
    validated_data: dict[str, Any],
    request: Any | None = None,
) -> KPI:
    """Create a new KPI version for updates to published content."""
    from kpi.serializers import KPICreateUpdateSerializer

    blocking_instance = check_active_workflow_in_version_chain(instance)
    if blocking_instance:
        _raise_linear_evolution_error(blocking_instance)

    payload = _build_kpi_payload_from_instance(instance)
    payload.update(validated_data)

    if "placements" not in validated_data:
        payload["placements"] = _build_kpi_placements_from_instance(instance)

    # Ensure request has user for serializer context
    if request is None:
        # Create a mock request-like object with user attribute
        class MockRequest:
            def __init__(self: "MockRequest", user: Any) -> None:
                self.user = user

        request = MockRequest(user)

    serializer = KPICreateUpdateSerializer(
        data=payload,
        context={"request": request},
    )
    serializer.is_valid(raise_exception=True)
    new_kpi = serializer.save()

    new_kpi.previous_version = instance
    new_kpi.version_number = instance.version_number + 1
    new_kpi.is_archived = False
    new_kpi.save(update_fields=["previous_version", "version_number", "is_archived"])

    submit_content_to_workflow(new_kpi, user, request=request)

    _before, _after = diff_snapshots(
        build_audit_snapshot(instance),
        build_audit_snapshot(new_kpi),
    )
    audit_log(
        actor=user,
        action="version_created",
        module=AuditModuleChoices.KPI,
        request=request,
        content_object=new_kpi,
        data_before=_before,
        data_after=_after,
        additional_data={"version_number": new_kpi.version_number},
    )
    return new_kpi


def _build_kpi_with_trends_payload_from_instance(
    instance: KPIWithTrends,
) -> dict[str, Any]:
    """Build a KPI With Trends payload from an existing instance."""
    from kpi.serializers import KPIWithTrendsCreateUpdateSerializer

    payload: dict[str, Any] = {}
    for field_name in KPIWithTrendsCreateUpdateSerializer.Meta.fields:
        if field_name == "placements":
            continue
        payload[field_name] = getattr(instance, field_name)
    return payload


def _build_kpi_with_trends_placements_from_instance(
    instance: KPIWithTrends,
) -> list[dict[str, Any]]:
    """Build placements payload from existing KPI With Trends placements."""
    placements_data: list[dict[str, Any]] = []
    main_ct = ContentType.objects.get_for_model(MainPage)
    gov_ct = ContentType.objects.get_for_model(Governorate)
    contentnode_ct = ContentType.objects.get_for_model(ContentNode)

    for placement in KPIWithTrendsPlacement.objects.filter(
        kpi_with_trends=instance,
    ):
        placement_dict: dict[str, Any] = {
            "topic_id": str(placement.topic.id),
        }

        if placement.content_type_id == main_ct.id:
            placement_dict["place"] = "main"
            # place_id is optional for main, but we can include it if available
            if placement.object_id:
                placement_dict["place_id"] = placement.object_id
        elif placement.content_type_id == gov_ct.id:
            placement_dict["place"] = "gov"
            placement_dict["place_id"] = placement.object_id
        elif placement.content_type_id == contentnode_ct.id:
            placement_dict["place"] = "topic"
            placement_dict["place_id"] = placement.object_id
        else:
            continue

        placements_data.append(placement_dict)
    return placements_data


@transaction.atomic
def create_kpi_with_trends_version_for_update(
    instance: KPIWithTrends,
    user: Any,
    validated_data: dict[str, Any],
    request: Any | None = None,
) -> KPIWithTrends:
    """Create a new KPI With Trends version for updates to published content."""
    from kpi.serializers import KPIWithTrendsCreateUpdateSerializer

    blocking_instance = check_active_workflow_in_version_chain(instance)
    if blocking_instance:
        _raise_linear_evolution_error(blocking_instance)

    payload = _build_kpi_with_trends_payload_from_instance(instance)
    payload.update(validated_data)

    if "placements" not in validated_data:
        payload["placements"] = _build_kpi_with_trends_placements_from_instance(
            instance,
        )

    # Ensure request has user for serializer context
    if request is None:
        # Create a mock request-like object with user attribute
        class MockRequest:
            def __init__(self: "MockRequest", user: Any) -> None:
                self.user = user

        request = MockRequest(user)

    serializer = KPIWithTrendsCreateUpdateSerializer(
        data=payload,
        context={"request": request},
    )
    serializer.is_valid(raise_exception=True)
    new_kpi_with_trends = serializer.save()

    new_kpi_with_trends.previous_version = instance
    new_kpi_with_trends.version_number = instance.version_number + 1
    new_kpi_with_trends.is_archived = False
    new_kpi_with_trends.save(
        update_fields=["previous_version", "version_number", "is_archived"],
    )

    submit_content_to_workflow(new_kpi_with_trends, user, request=request)

    _before, _after = diff_snapshots(
        build_audit_snapshot(instance),
        build_audit_snapshot(new_kpi_with_trends),
    )
    audit_log(
        actor=user,
        action="version_created",
        module=AuditModuleChoices.KPI_WITH_TRENDS,
        request=request,
        content_object=new_kpi_with_trends,
        data_before=_before,
        data_after=_after,
        additional_data={"version_number": new_kpi_with_trends.version_number},
    )
    return new_kpi_with_trends


def _build_dataset_payload_from_instance(
    instance: Dataset,
) -> dict[str, Any]:
    """Build a Dataset payload from an existing instance."""
    return {
        "node": instance.node_id,
        "shared_with_users": list(
            instance.shared_with_users.values_list("id", flat=True),
        ),
        "superset_dataset_id": instance.superset_dataset_id,
        "name_en": instance.name_en,
        "name_ar": instance.name_ar,
        "selected_columns": instance.selected_columns,
    }


@transaction.atomic
def create_dataset_version_for_update(
    instance: Dataset,
    user: Any,
    validated_data: dict[str, Any],
    request: Any | None = None,
) -> Dataset:
    """Create a new Dataset version for updates to published content."""
    from superset_integration.serializers import DatasetCreateSerializer

    blocking_instance = check_active_workflow_in_version_chain(instance)
    if blocking_instance:
        _raise_linear_evolution_error(blocking_instance)

    payload = _build_dataset_payload_from_instance(instance)
    payload.update(validated_data)

    if request is None:

        class MockRequest:
            def __init__(self: "MockRequest", user: Any) -> None:
                self.user = user

        request = MockRequest(user)

    serializer = DatasetCreateSerializer(
        data=payload,
        context={
            "request": request,
            "skip_published_id_conflict_validation": True,
        },
    )
    serializer.is_valid(raise_exception=True)
    new_dataset = serializer.save()

    new_dataset.previous_version = instance
    new_dataset.version_number = instance.version_number + 1
    new_dataset.is_archived = False
    new_dataset.save(
        update_fields=["previous_version", "version_number", "is_archived"],
    )

    submit_content_to_workflow(new_dataset, user, request=request)

    _before, _after = diff_snapshots(
        build_audit_snapshot(instance),
        build_audit_snapshot(new_dataset),
    )
    audit_log(
        actor=user,
        action="version_created",
        module=AuditModuleChoices.DATASET,
        request=request,
        content_object=new_dataset,
        data_before=_before,
        data_after=_after,
        additional_data={"version_number": new_dataset.version_number},
    )
    return new_dataset


def _validate_publish_uniqueness_for_content(content_object: Any) -> None:
    """Validate publish-time uniqueness constraints for versioned content."""
    if isinstance(content_object, Dataset):
        validate_dataset_publish_uniqueness(content_object)
    # elif isinstance(content_object, Dashboard):
    #     validate_dashboard_publish_uniqueness(content_object)


def validate_dashboard_publish_uniqueness(dashboard: Dashboard) -> None:
    """Ensure no other active published dashboard conflicts with this dashboard IDs."""
    published_dashboards = get_latest_published_versions(
        Dashboard,
        Dashboard.objects.filter(is_archived=False),
    ).exclude(id=dashboard.id)

    # Allow promoting a new version of the same dashboard by excluding previous version.
    if dashboard.previous_version_id:
        published_dashboards = published_dashboards.exclude(
            id=dashboard.previous_version_id,
        )

    # Check for conflicts with English dashboard ID
    if (
        dashboard.superset_dashboard_id_en
        and published_dashboards.filter(
            superset_dashboard_id_en=dashboard.superset_dashboard_id_en,
        ).exists()
    ):
        raise ValidationError(
            _(
                "Another published dashboard already uses this Superset dashboard ID (English).",
            ),
            code="duplicate_published_superset_dashboard_id",
        )
    # Check for conflicts with Arabic dashboard ID
    if (
        dashboard.superset_dashboard_id_ar
        and published_dashboards.filter(
            superset_dashboard_id_ar=dashboard.superset_dashboard_id_ar,
        ).exists()
    ):
        raise ValidationError(
            _(
                "Another published dashboard already uses this Superset dashboard ID (Arabic).",
            ),
            code="duplicate_published_superset_dashboard_id",
        )

    # Check conflicts for English embed UUID
    if (
        dashboard.embed_uuid_en
        and published_dashboards.filter(
            embed_uuid_en=dashboard.embed_uuid_en,
        ).exists()
    ):
        raise ValidationError(
            _("Another published dashboard already uses this embed UUID (English)."),
            code="duplicate_published_embed_uuid",
        )

    # Check conflicts for Arabic embed UUID
    if (
        dashboard.embed_uuid_ar
        and published_dashboards.filter(
            embed_uuid_ar=dashboard.embed_uuid_ar,
        ).exists()
    ):
        raise ValidationError(
            _("Another published dashboard already uses this embed UUID (Arabic)."),
            code="duplicate_published_embed_uuid",
        )


def validate_dataset_publish_uniqueness(dataset: Dataset) -> None:
    """Ensure no other active published dataset conflicts by Superset dataset ID."""
    published_datasets = get_latest_published_versions(
        Dataset,
        Dataset.objects.filter(
            is_archived=False,
            superset_dataset_id=dataset.superset_dataset_id,
        ),
    ).exclude(id=dataset.id)

    if dataset.previous_version_id:
        published_datasets = published_datasets.exclude(id=dataset.previous_version_id)

    if published_datasets.exists():
        raise ValidationError(
            _("Another published dataset already uses this Superset dataset ID."),
            code="duplicate_published_superset_dataset_id",
        )


def _build_dashboard_payload_from_instance(
    instance: Dashboard,
) -> dict[str, Any]:
    """Build a Dashboard payload from an existing instance."""
    return {
        "name_en": instance.name_en,
        "name_ar": instance.name_ar,
        "description_en": instance.description_en,
        "description_ar": instance.description_ar,
        "entity_id": instance.object_id,
        "shared_with_users": list(
            instance.shared_with_users.values_list("id", flat=True),
        ),
    }


def _copy_provider_configs(source: Dashboard, target: Dashboard) -> None:
    """Duplicate active DashboardProviderConfig rows from *source* to *target*.

    Called during version creation so the new version inherits all provider
    configs (Superset embed UUIDs, Flourish HTML snippets, etc.) from the
    previous published version.
    """
    from superset_integration.models import DashboardProviderConfig

    configs = source.provider_configs.filter(is_active=True)
    DashboardProviderConfig.objects.bulk_create(
        [
            DashboardProviderConfig(
                dashboard=target,
                provider=cfg.provider,
                language=cfg.language,
                embed_type=cfg.embed_type,
                external_id=cfg.external_id,
                embed_payload=cfg.embed_payload,
                is_active=True,
            )
            for cfg in configs
        ],
        ignore_conflicts=True,
    )


@transaction.atomic
def create_dashboard_version_for_update(
    instance: Dashboard,
    user: Any,
    validated_data: dict[str, Any],
    request: Any | None = None,
) -> Dashboard:
    """Create a new Dashboard version for updates to published content."""
    from superset_integration.serializers import DashboardCreateUpdateSerializer

    blocking_instance = check_active_workflow_in_version_chain(instance)
    if blocking_instance:
        _raise_linear_evolution_error(blocking_instance)

    payload = _build_dashboard_payload_from_instance(instance)
    payload.update(validated_data)
    payload.setdefault("entity_id", instance.object_id)
    shared_with_users = payload.get("shared_with_users")
    if isinstance(shared_with_users, list) and shared_with_users:
        first_item = shared_with_users[0]
        if hasattr(first_item, "id"):
            payload["shared_with_users"] = [
                str(u.id) for u in shared_with_users if hasattr(u, "id")
            ]

    # Remove provider configs from payload — they are copied separately below
    # to avoid re-running external API calls (Superset enable_embedding, etc.).
    payload.pop("providers", None)

    if request is None:

        class MockRequest:
            def __init__(self: "MockRequest", user: Any) -> None:
                self.user = user

        request = MockRequest(user)

    serializer = DashboardCreateUpdateSerializer(
        data=payload,
        context={
            "request": request,
            "allow_entity_conflict_for_version": True,
            "source_dashboard_id": str(instance.id),
            "skip_published_id_conflict_validation": True,
        },
    )
    serializer.is_valid(raise_exception=True)
    new_dashboard = serializer.save()

    new_dashboard.previous_version = instance
    new_dashboard.version_number = instance.version_number + 1
    new_dashboard.is_archived = False
    new_dashboard.save(
        update_fields=[
            "previous_version",
            "version_number",
            "is_archived",
        ],
    )

    # Copy provider configs from the previous version to the new version.
    _copy_provider_configs(instance, new_dashboard)

    submit_content_to_workflow(new_dashboard, user, request=request)

    _before, _after = diff_snapshots(
        build_audit_snapshot(instance),
        build_audit_snapshot(new_dashboard),
    )
    audit_log(
        actor=user,
        action="version_created",
        module=AuditModuleChoices.DASHBOARD,
        request=request,
        content_object=new_dashboard,
        data_before=_before,
        data_after=_after,
        additional_data={"version_number": new_dashboard.version_number},
    )
    return new_dashboard


def _build_content_node_payload_from_instance(
    instance: ContentNode,
) -> dict[str, Any]:
    """Build a ContentNode payload from an existing instance."""
    return {
        "name_en": instance.name_en,
        "name_ar": instance.name_ar,
        "description_en": instance.description_en,
        "description_ar": instance.description_ar,
        "metadata": instance.metadata,
        "parent": instance.parent.id if instance.parent else None,
    }


def _clone_content_node_metadata(
    source: ContentNode,
    target: ContentNode,
) -> None:
    """Clone topic/section metadata from source node to target node."""
    if source.type == "topic" and hasattr(source, "topic_meta"):
        TopicMetadata.objects.update_or_create(
            node=target,
            defaults={
                "icon": source.topic_meta.icon,
            },
        )
    elif source.type == "section" and hasattr(source, "section_meta"):
        SectionMetadata.objects.update_or_create(
            node=target,
            defaults={
                "section_role": source.section_meta.section_role,
                "icon": source.section_meta.icon,
            },
        )


def _reparent_children_to_new_version(
    old_parent: ContentNode,
    new_parent: ContentNode,
) -> None:
    """Move direct children from old parent version to new parent version."""
    ContentNode.objects.filter(parent=old_parent).update(parent=new_parent)


def _update_kpi_placements_to_new_content_node(
    old_content_node: ContentNode,
    new_content_node: ContentNode,
) -> None:
    """Update KPI placements that reference the old ContentNode version."""
    from kpi.models import KPIPlacement

    content_type = ContentType.objects.get_for_model(ContentNode)
    KPIPlacement.objects.filter(
        content_type=content_type,
        object_id=str(old_content_node.id),
    ).update(object_id=str(new_content_node.id))


def _update_kpi_with_trends_placements_to_new_content_node(
    old_content_node: ContentNode,
    new_content_node: ContentNode,
) -> None:
    """Update KPI With Trends placements that reference the old ContentNode version.

    KPIWithTrendsPlacement has two fields that can reference ContentNode:
    1. `topic` (ForeignKey): References a Topic or Section ContentNode
    2. `place` (GenericForeignKey via content_type + object_id): Can be MainPage,
       Governorate, or a Topic ContentNode

    Update logic:
    - If old_content_node is a "section": Update `topic` field (sections are always in topic field)
    - If old_content_node is a "topic":
      * Update `topic` field (for placements where place is "main" or "gov")
      * Update `object_id` (for placements where place is a Topic ContentNode)
    """
    from kpi.models import KPIWithTrendsPlacement

    content_type = ContentType.objects.get_for_model(ContentNode)
    content_node_type = old_content_node.type

    if content_node_type == "section":
        # Sections are always referenced in the `topic` field
        # (sections appear on topic detail pages, so place is a Topic ContentNode)
        KPIWithTrendsPlacement.objects.filter(topic=old_content_node).update(
            topic=new_content_node,
        )
    elif content_node_type == "topic":
        # Topics can be referenced in two places:
        # 1. In `topic` field (when place is "main" or "gov")
        # 2. In `place` field via object_id (when place is a Topic ContentNode)
        KPIWithTrendsPlacement.objects.filter(topic=old_content_node).update(
            topic=new_content_node,
        )
        KPIWithTrendsPlacement.objects.filter(
            content_type=content_type,
            object_id=str(old_content_node.id),
        ).update(object_id=str(new_content_node.id))


def _update_datasets_to_new_content_node(
    old_content_node: ContentNode,
    new_content_node: ContentNode,
) -> None:
    """Update datasets that reference the old ContentNode version."""
    from superset_integration.models import Dataset

    Dataset.objects.filter(node=old_content_node).update(node=new_content_node)


def _update_dashboards_to_new_content_node(
    old_content_node: ContentNode,
    new_content_node: ContentNode,
) -> None:
    """Update dashboards that reference the old ContentNode version."""
    from superset_integration.models import Dashboard

    content_type = ContentType.objects.get_for_model(ContentNode)
    Dashboard.objects.filter(
        content_type=content_type,
        object_id=str(old_content_node.id),
    ).update(object_id=str(new_content_node.id))


def _update_calendar_events_to_new_content_node(
    old_content_node: ContentNode,
    new_content_node: ContentNode,
) -> None:
    """Update calendar events that reference the old ContentNode version.

    CalendarEvent has two fields that can reference ContentNode:
    1. `topic` (ForeignKey): References a Topic ContentNode (required)
    2. `section` (ForeignKey): References a Section ContentNode (optional)

    Update logic:
    - If old_content_node is a "topic": Update `topic` field
    - If old_content_node is a "section": Update `section` field
    """
    from calendar_events.models import CalendarEvent

    content_node_type = old_content_node.type

    if content_node_type == "topic":
        # Update calendar events where topic field references the old ContentNode
        CalendarEvent.objects.filter(topic=old_content_node).update(
            topic=new_content_node,
        )
    elif content_node_type == "section":
        # Update calendar events where section field references the old ContentNode
        CalendarEvent.objects.filter(section=old_content_node).update(
            section=new_content_node,
        )


def _update_topic_follows_to_new_content_node(
    old_content_node: ContentNode,
    new_content_node: ContentNode,
) -> None:
    """Update topic follow records to point to the new topic version."""
    from content.models import TopicFollow

    # TopicFollow only references ContentNode with type="topic".
    # For non-topic nodes this update is effectively a no-op.
    TopicFollow.objects.filter(topic=old_content_node).update(topic=new_content_node)


def _cleanup_content_node_references_on_delete(content_node: ContentNode) -> None:
    """Clean up all references to a ContentNode before deletion.

    This handles GenericForeignKey relationships that don't cascade automatically:
    - KPIPlacement.entity (GenericForeignKey)
    - KPIWithTrendsPlacement.place (GenericForeignKey, when place is ContentNode)
    - Dashboard.entity (GenericForeignKey, when entity is ContentNode)

    Also handles ForeignKey relationships that cascade but leave orphaned objects:
    - KPIWithTrendsPlacement.topic (ForeignKey CASCADE - placement deleted, but KPIWithTrends may remain)

    Deletes KPI and KPIWithTrends objects that have no remaining placements
    after the ContentNode-related placements are deleted.

    Note: Other ForeignKey relationships with CASCADE are handled automatically by Django.
    """
    from kpi.models import KPI, KPIPlacement, KPIWithTrends, KPIWithTrendsPlacement
    from superset_integration.models import Dashboard

    content_type = ContentType.objects.get_for_model(ContentNode)
    content_node_id = str(content_node.id)

    # Get KPIs that will lose placements (GenericForeignKey - entity is ContentNode)
    kpi_placements_to_delete = KPIPlacement.objects.filter(
        content_type=content_type,
        object_id=content_node_id,
    )
    kpi_ids_to_check = list(
        kpi_placements_to_delete.values_list("kpi_id", flat=True).distinct(),
    )

    # Delete KPIPlacement records where entity is this ContentNode
    kpi_placements_to_delete.delete()

    # Delete KPIs that have no remaining placements
    for kpi_id in kpi_ids_to_check:
        if not KPIPlacement.objects.filter(kpi_id=kpi_id).exists():
            KPI.objects.filter(id=kpi_id).delete()

    # Get KPIWithTrends that will lose placements in two scenarios:
    # 1. Where place is this ContentNode (GenericForeignKey)
    # 2. Where topic is this ContentNode (ForeignKey - will cascade, but we check for orphans)
    kpi_with_trends_placements_by_place = KPIWithTrendsPlacement.objects.filter(
        content_type=content_type,
        object_id=content_node_id,
    )
    kpi_with_trends_placements_by_topic = KPIWithTrendsPlacement.objects.filter(
        topic=content_node,
    )

    # Collect all KPIWithTrends IDs that will be affected
    kpi_with_trends_ids_to_check = list(
        set(
            list(
                kpi_with_trends_placements_by_place.values_list(
                    "kpi_with_trends_id",
                    flat=True,
                ),
            )
            + list(
                kpi_with_trends_placements_by_topic.values_list(
                    "kpi_with_trends_id",
                    flat=True,
                ),
            ),
        ),
    )

    # Delete KPIWithTrendsPlacement records where place is this ContentNode
    # (when place is a Topic ContentNode - GenericForeignKey)
    kpi_with_trends_placements_by_place.delete()

    # Note: KPIWithTrendsPlacement records where topic is this ContentNode
    # will be automatically deleted by Django CASCADE, but we check for orphans below

    # Delete KPIWithTrends that have no remaining placements
    # (This handles both GenericForeignKey deletions and ForeignKey CASCADE deletions)
    for kpi_with_trends_id in kpi_with_trends_ids_to_check:
        if not KPIWithTrendsPlacement.objects.filter(
            kpi_with_trends_id=kpi_with_trends_id,
        ).exists():
            KPIWithTrends.objects.filter(id=kpi_with_trends_id).delete()

    # Delete Dashboard records where entity is this ContentNode
    # (when entity is a Section ContentNode)
    Dashboard.objects.filter(
        content_type=content_type,
        object_id=content_node_id,
    ).delete()


def _update_all_content_node_references(
    old_content_node: ContentNode,
    new_content_node: ContentNode,
) -> None:
    """Update all content references to point to the new ContentNode version.

    This includes:
    - Direct children (ContentNode.parent)
    - KPI placements (KPIPlacement.entity via GenericForeignKey)
    - KPI With Trends placements:
      * KPIWithTrendsPlacement.topic (ForeignKey to Topic/Section)
      * KPIWithTrendsPlacement.place (GenericForeignKey, can be Topic ContentNode)
    - Datasets (Dataset.node ForeignKey to Folder)
    - Dashboards (Dashboard.entity via GenericForeignKey to Section)
    - Calendar Events:
      * CalendarEvent.topic (ForeignKey to Topic)
      * CalendarEvent.section (ForeignKey to Section)
    - Topic follows (TopicFollow.topic ForeignKey to Topic)
    """
    _reparent_children_to_new_version(old_content_node, new_content_node)
    _update_kpi_placements_to_new_content_node(old_content_node, new_content_node)
    _update_kpi_with_trends_placements_to_new_content_node(
        old_content_node,
        new_content_node,
    )
    _update_datasets_to_new_content_node(old_content_node, new_content_node)
    _update_dashboards_to_new_content_node(old_content_node, new_content_node)
    _update_calendar_events_to_new_content_node(old_content_node, new_content_node)
    _update_topic_follows_to_new_content_node(old_content_node, new_content_node)


@transaction.atomic
def create_content_node_version_for_update(
    instance: ContentNode,
    user: Any,
    validated_data: dict[str, Any],
    request: Any | None = None,
) -> ContentNode:
    """Create a new ContentNode version for updates to published content."""
    from content.serializers import ContentNodeCreateSerializer

    blocking_instance = check_active_workflow_in_version_chain(instance)
    if blocking_instance:
        _raise_linear_evolution_error(blocking_instance)
    # Enforce linear evolution: do not allow creating another new version from
    # this published instance if there is already a newer, non-archived version
    # in the same version chain (e.g., an existing draft).
    if has_newer_unarchived_version_in_chain(instance):
        raise ValidationError(
            {
                "detail": _(
                    "Cannot create a new version while a newer draft content node "
                    "version already exists. Update or submit the latest version instead.",
                ),
            },
            code="newer_draft_in_chain",
        )

    # Start from a payload built from the existing instance
    payload = _build_content_node_payload_from_instance(instance)

    # validated_data comes from a previous serializer and may contain model
    # instances (e.g. parent=ContentNode). For a create serializer with
    # data=payload, ForeignKey fields must be primitive PKs, not model objects.
    # So we merge all non-parent fields, and if parent is provided, we convert
    # it to its ID explicitly.
    validated_parent = validated_data.get("parent")
    for key, value in validated_data.items():
        if key == "parent":
            continue
        payload[key] = value
    if validated_parent is not None:
        payload["parent"] = validated_parent.id

    if request is None:

        class MockRequest:
            def __init__(self: "MockRequest", user: Any) -> None:
                self.user = user

        request = MockRequest(user)
    serializer = ContentNodeCreateSerializer(
        data=payload,
        context={
            "request": request,
            "node_type": instance.type,
            # Pass the source instance so serializers can treat this as a new version
            # and exclude its entire version chain from name uniqueness checks.
            "version_source": instance,
        },
    )
    serializer.is_valid(raise_exception=True)
    # At this point serializer.validated_data["parent"] is a proper ContentNode
    # instance (or None). Use that as the parent so that any override in the
    # incoming request is respected.
    new_node = serializer.save(
        type=instance.type,
        parent=serializer.validated_data.get("parent") or instance.parent,
    )

    new_node.previous_version = instance
    new_node.version_number = instance.version_number + 1
    new_node.is_archived = False
    new_node.save(
        update_fields=["previous_version", "version_number", "is_archived"],
    )

    _clone_content_node_metadata(instance, new_node)
    # Note: Re-parenting is deferred until the new version is published
    # to avoid linking children to an unpublished parent
    submit_content_to_workflow(new_node, user, request=request)

    _before, _after = diff_snapshots(
        build_audit_snapshot(instance),
        build_audit_snapshot(new_node),
    )
    audit_log(
        actor=user,
        action="version_created",
        module=_CONTENT_NODE_TYPE_TO_AUDIT_MODULE.get(
            instance.type,
            AuditModuleChoices.TOPIC,
        ),
        request=request,
        content_object=new_node,
        data_before=_before,
        data_after=_after,
        additional_data={"version_number": new_node.version_number},
    )
    return new_node


def _notify_topic_followers_on_publish(content_object: Any) -> None:
    """Notify topic followers when content is published.

    Args:
        content_object: The published content object
    """
    from content.services import get_impacted_topics_for_publish, resolve_notification_type_for_content
    from notifications.tasks import send_topic_follow_notifications_async

    # Get impacted topics
    topics = get_impacted_topics_for_publish(content_object)
    if not topics:
        return

    # Resolve notification type
    notification_type = resolve_notification_type_for_content(content_object)

    # Get content type and object ID for the async task
    content_type = ContentType.objects.get_for_model(type(content_object))
    topic_ids = [str(topic.id) for topic in topics]

    # Enqueue only after DB commit so worker sees updated references/follows.
    transaction.on_commit(
        lambda: send_topic_follow_notifications_async.delay(
            content_type_id=content_type.id,
            object_id=str(content_object.id),
            notification_type=notification_type,
            topic_ids=topic_ids,
        ),
    )


def publish_content_version(content_object: Any) -> None:
    """Archive previous version when a new version is approved and notify topic followers."""
    from applications.models import ResearcherApplication

    if isinstance(
        content_object,
        (KPI, KPIWithTrends, ContentNode, Dataset, Dashboard),
    ):
        previous_version = content_object.previous_version
        if previous_version:
            previous_version.is_archived = True
            previous_version.save(update_fields=["is_archived"])

            # For ContentNode, update all references to the new published version
            # This ensures all references (children, KPIs, datasets, dashboards) are
            # only linked to published ContentNode versions
            if isinstance(content_object, ContentNode):
                _update_all_content_node_references(previous_version, content_object)

    audit_log(
        action="published",
        module=_resolve_audit_module(content_object),
        content_object=content_object,
        data_after=build_audit_snapshot(content_object),
    )

    # Handle researcher application completion: grant RESEARCHER capability
    if isinstance(content_object, ResearcherApplication):
        _grant_researcher_capability(content_object)
        return

    # Request data applications: publish the output so the applicant can see it
    from applications.models import RequestDataApplication as _RDA

    if isinstance(content_object, _RDA):
        _publish_request_data_output(content_object)
        return

    from applications.models import ExternalEntityExcelApplication as _EEE

    if isinstance(content_object, _EEE):
        _on_external_entity_excel_approved(content_object)
        return

    # Notify topic followers about the published content (even for first-time publishes)
    _notify_topic_followers_on_publish(content_object)


def export_external_entity_excel_to_parquet(application: Any) -> None:
    """Convert filled files to Parquet and upload to external MinIO/S3 bucket.

    Configuration (in Django settings):
    - EXTERNAL_MINIO_PARQUET_BUCKET: target bucket name (required to enable export).
    - EXTERNAL_MINIO_ENDPOINT_URL: custom endpoint URL for MinIO (optional; falls back to default).
    """
    from io import BytesIO
    from pathlib import Path

    import boto3
    import pandas as pd
    from django.conf import settings

    from applications.models import ExternalEntityExcelFilledFile

    bucket = getattr(settings, "EXTERNAL_MINIO_PARQUET_BUCKET", None)
    if not bucket:
        # Misconfiguration: no target bucket defined; keep behavior harmless.
        logger.warning(
            "EXTERNAL_MINIO_PARQUET_BUCKET not configured; skipping external "
            "Parquet export for ExternalEntityExcelApplication %s",
            application.id,
        )
        return

    endpoint_url = getattr(settings, "EXTERNAL_MINIO_ENDPOINT_URL", None)
    client = boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=getattr(settings, "EXTERNAL_MINIO_ACCESS_KEY", None),
        aws_secret_access_key=getattr(settings, "EXTERNAL_MINIO_SECRET_KEY", None),
    )

    prefix = f"external-entity-excel/{application.application_number}/"

    filled_files = ExternalEntityExcelFilledFile.objects.filter(
        application=application,
    )

    uploaded_count = 0
    for filled in filled_files:
        file_field = filled.file
        if not file_field:
            logger.warning(
                "Skipping filled file row %s: missing file reference.",
                filled.id,
            )
            continue
        name = Path(file_field.name).name
        ext = Path(name).suffix.lower()

        file_field.open("rb")
        try:
            if ext == ".csv":
                df = pd.read_csv(file_field)
            elif ext in {".xls", ".xlsx"}:
                df = pd.read_excel(file_field)
            else:
                logger.warning(
                    "Skipping unsupported filled file extension '%s' for file '%s'.",
                    ext,
                    name,
                )
                continue
        finally:
            file_field.close()

        buf = BytesIO()
        # pyarrow engine is available via requirements; fall back to default if needed.
        df.to_parquet(buf, index=False)
        buf.seek(0)

        parquet_name = f"{Path(name).stem}.parquet"
        key = prefix + parquet_name

        try:
            client.upload_fileobj(buf, bucket, key)
            uploaded_count += 1
            logger.info(
                "Uploaded parquet export for ExternalEntityExcelApplication %s: %s",
                application.id,
                key,
            )
        except Exception:
            logger.exception(
                "Failed to upload Parquet file '%s' for ExternalEntityExcelApplication %s",
                key,
                application.id,
            )
    logger.info(
        "Parquet export completed for ExternalEntityExcelApplication %s. Uploaded %d/%d file(s).",
        application.id,
        uploaded_count,
        filled_files.count(),
    )


def _on_external_entity_excel_approved(application: Any) -> None:
    """Post-approval hook for external-entity Excel workflow.

    Schedules Parquet conversion/upload as an async Celery job.
    """
    from workflow.tasks import export_external_entity_excel_parquet_async

    app_id = str(application.id)
    transaction.on_commit(
        lambda: export_external_entity_excel_parquet_async.delay(app_id),
    )


def _grant_researcher_capability(application: Any) -> None:
    """Grant RESEARCHER capability to the user when application is approved."""
    from identity.models import PublicCapabilitiesChoices, PublicCapability

    PublicCapability.objects.update_or_create(
        user=application.user,
        capability_code=PublicCapabilitiesChoices.RESEARCHER,
        defaults={"verified": True},
    )
    # Note: Application status is derived from workflow instance, not stored on model


def _publish_request_data_output(application: Any) -> None:
    """Mark the request-data output as published so the applicant can see it."""
    from applications.models import RequestDataApplicationOutput

    RequestDataApplicationOutput.objects.filter(
        application=application,
        is_published=False,
    ).update(is_published=True)


# ---------------------------------------------------------------------------
# Reopen application workflow for correction
# ---------------------------------------------------------------------------

_ALLOWED_REOPEN_CONTENT_TYPES = frozenset(
    {"researcherapplication", "requestdataapplication"},
)


def _undo_application_approval_side_effects(content_object: Any) -> None:
    """Reverse side effects applied when an application was approved.

    - ResearcherApplication: delete the RESEARCHER PublicCapability row.
    - RequestDataApplication: unpublish all outputs.
    """
    from applications.models import RequestDataApplication, RequestDataApplicationOutput, ResearcherApplication
    from identity.models import PublicCapabilitiesChoices, PublicCapability

    if isinstance(content_object, ResearcherApplication):
        PublicCapability.objects.filter(
            user=content_object.user,
            capability_code=PublicCapabilitiesChoices.RESEARCHER,
        ).delete()

    elif isinstance(content_object, RequestDataApplication):
        RequestDataApplicationOutput.objects.filter(
            application=content_object,
            is_published=True,
        ).update(is_published=False)


@transaction.atomic
def reopen_application_workflow(
    workflow_instance: WorkflowInstance,
    target_step_execution_id: str,
    user: Any,
    *,
    notes: str = "",
    request: Any | None = None,
) -> WorkflowInstance:
    """Reopen a terminal application workflow to a chosen review step.

    Only allowed for researcher / request-data applications whose
    workflow instance is in a terminal state (COMPLETED or REJECTED).
    The instance is returned to the review pool (unassigned) with the
    chosen step set to IN_PROGRESS.
    """
    from applications.models import RequestDataApplication, ResearcherApplication

    # --- guard: terminal status only ---
    if workflow_instance.status not in (
        WorkflowExecutionStatusChoices.COMPLETED,
        WorkflowExecutionStatusChoices.REJECTED,
    ):
        logger.warning(
            "Workflow reopen failed: invalid status",
            extra={
                "event": "workflow.reopen.failed.invalid_status",
                "workflow_instance_id": str(workflow_instance.id),
                "status": workflow_instance.status,
            },
        )
        raise ValidationError(
            _("Only completed or rejected workflows can be reopened."),
            code="invalid_status_for_reopen",
        )

    # --- guard: applications only ---
    content_object = workflow_instance.content_object
    if not isinstance(content_object, (ResearcherApplication, RequestDataApplication)):
        logger.warning(
            "Workflow reopen failed: unsupported content type",
            extra={
                "event": "workflow.reopen.failed.content_type_not_supported",
                "workflow_instance_id": str(workflow_instance.id),
                "content_type": (
                    content_object.__class__.__name__ if content_object else None
                ),
            },
        )
        raise ValidationError(
            _("Reopen is only supported for application workflows."),
            code="content_type_not_supported",
        )

    # --- guard: validate target step ---
    try:
        target_step = StepExecution.objects.get(
            id=target_step_execution_id,
            workflow_instance=workflow_instance,
        )
    except StepExecution.DoesNotExist:
        logger.warning(
            "Workflow reopen failed: target step not found",
            extra={
                "event": "workflow.reopen.failed.target_step_not_found",
                "workflow_instance_id": str(workflow_instance.id),
                "target_step_execution_id": str(target_step_execution_id),
            },
        )
        raise ValidationError(
            _("Target step execution not found for this workflow instance."),
            code="target_step_not_found",
        )

    if target_step.is_submitter_step:
        logger.warning(
            "Workflow reopen failed: submitter step is not allowed",
            extra={
                "event": "workflow.reopen.failed.submitter_step_not_allowed",
                "workflow_instance_id": str(workflow_instance.id),
                "target_step_execution_id": str(target_step.id),
            },
        )
        raise ValidationError(
            _("Cannot reopen to the submitter step."),
            code="submitter_step_not_allowed",
        )

    previous_status = workflow_instance.status

    # --- undo approval side effects when reopening from COMPLETED ---
    if previous_status == WorkflowExecutionStatusChoices.COMPLETED:
        _undo_application_approval_side_effects(content_object)
        workflow_instance.completed_at = None
        workflow_instance.published_at = None

    elif previous_status == WorkflowExecutionStatusChoices.REJECTED:
        workflow_instance.completed_at = None

    # --- reset target step to IN_PROGRESS ---
    target_step.status = StepExecutionStatusChoices.IN_PROGRESS
    target_step.started_at = timezone.now()
    target_step.completed_at = None
    target_step.assigned_to = None
    target_step.notes = ""
    target_step.error_message = ""
    target_step.save()

    # --- reset downstream steps (higher step_order, non-submitter) to PENDING ---
    StepExecution.objects.filter(
        workflow_instance=workflow_instance,
        step_order__gt=target_step.step_order,
        is_submitter_step=False,
    ).update(
        status=StepExecutionStatusChoices.PENDING,
        started_at=None,
        completed_at=None,
        assigned_to=None,
        notes="",
        error_message="",
    )

    # --- update workflow instance: back in the pool ---
    workflow_instance.current_step = target_step
    workflow_instance.status = WorkflowExecutionStatusChoices.ACTIVE
    workflow_instance.reset_assignment()
    workflow_instance.save()

    # --- WorkflowAudit ---
    WorkflowAudit.objects.create(
        workflow_instance=workflow_instance,
        action_type=ActionAuditTypeChoices.WORKFLOW_REOPENED,
        actor=user,
        target_step=target_step,
        data_before={"status": previous_status},
        data_after={"status": WorkflowExecutionStatusChoices.ACTIVE},
        additional_data={
            "target_step_execution_id": str(target_step.id),
            "target_step_name_en": target_step.step_name_en,
        },
        notes=notes,
    )

    # --- Centralized AuditLog ---
    audit_log(
        actor=user,
        action="workflow_reopened",
        module=_resolve_audit_module(content_object),
        request=request,
        content_object=content_object,
        data_before={"workflow_status": previous_status},
        data_after={"workflow_status": WorkflowExecutionStatusChoices.ACTIVE},
        additional_data={
            "workflow_instance_id": str(workflow_instance.id),
            "target_step_execution_id": str(target_step.id),
            "target_step_name_en": target_step.step_name_en,
            "note": notes,
        },
    )

    # --- Notify reviewers with the target step's role ---
    if target_step.role:
        users_with_role = User.objects.filter(
            user_roles__role=target_step.role,
            is_active=True,
        ).distinct()
        _create_workflow_notification(
            users=list(users_with_role),
            notification_type=NotificationType.WORKFLOW_REOPENED,
            workflow_instance=workflow_instance,
            metadata={
                "workflow_status": workflow_instance.status,
                "target_step_name_en": target_step.step_name_en,
                "note": notes,
            },
        )

    # --- Optionally notify the original submitter ---
    if workflow_instance.submitted_by:
        _create_workflow_notification(
            user=workflow_instance.submitted_by,
            notification_type=NotificationType.WORKFLOW_REOPENED,
            workflow_instance=workflow_instance,
            metadata={
                "workflow_status": workflow_instance.status,
                "note": notes,
            },
        )

    logger.info(
        "Workflow reopened successfully",
        extra={
            "event": "workflow.reopen.succeeded",
            "workflow_instance_id": str(workflow_instance.id),
            "actor_id": str(user.id),
            "target_step_execution_id": str(target_step.id),
            "previous_status": previous_status,
            "new_status": workflow_instance.status,
        },
    )
    return workflow_instance


def get_reopen_target_steps(
    workflow_instance: WorkflowInstance,
) -> models.QuerySet[StepExecution]:
    """Return eligible StepExecution rows an operator can reopen to.

    Excludes the synthetic submitter step.
    """
    return StepExecution.objects.filter(
        workflow_instance=workflow_instance,
        is_submitter_step=False,
    ).order_by("step_order")
