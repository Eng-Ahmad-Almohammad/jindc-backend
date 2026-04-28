"""Celery tasks for workflow step deadline checking and escalation."""

import logging

from celery import shared_task
from django.db import transaction
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(
    name="workflow.tasks.check_workflow_step_deadlines",
    ignore_result=True,
)
def check_workflow_step_deadlines() -> None:
    """Check all in-progress step executions for deadline violations.

    For each overdue step (where no escalation has already been recorded),
    creates an escalation event, snapshots the recipients, and sends
    notifications to all active users who hold the step's role.
    """
    from identity.models import User
    from notifications.models import NotificationType
    from notifications.services import create_bulk_notifications
    from workflow.models import (
        StepEscalationEvent,
        StepEscalationRecipient,
        StepExecution,
        StepExecutionStatusChoices,
        WorkflowStepDeadlineConfig,
    )
    from workflow.utils import business_days_between

    now = timezone.now()
    logger.info(
        "Workflow step deadline check started",
        extra={
            "event": "workflow.deadline_check.started",
            "checked_at": now.isoformat(),
        },
    )

    configs = WorkflowStepDeadlineConfig.objects.select_related(
        "workflow",
        "step",
    ).all()

    if not configs.exists():
        logger.info(
            "Workflow step deadline check skipped: no configuration",
            extra={
                "event": "workflow.deadline_check.skipped.no_config",
            },
        )
        return

    config_lookup: dict[tuple[str, str], WorkflowStepDeadlineConfig] = {
        (cfg.workflow_id, cfg.step_id): cfg for cfg in configs
    }

    configured_workflow_ids = {cfg.workflow_id for cfg in configs}

    step_executions = (
        StepExecution.objects.filter(
            status=StepExecutionStatusChoices.IN_PROGRESS,
            started_at__isnull=False,
            workflow_instance__workflow_id__in=configured_workflow_ids,
        )
        .select_related(
            "workflow_instance",
            "workflow_instance__workflow",
            "step",
            "role",
        )
        .exclude(escalation_event__isnull=False)
    )

    escalated = 0

    for se in step_executions:
        wi = se.workflow_instance
        cfg = config_lookup.get((wi.workflow_id, se.step_id))
        if cfg is None:
            continue

        # required_days = allowed business days on the step (not an extra grace day).
        # Escalate once elapsed business days reach the limit (e.g. submit 18 Mar 23:59,
        # required_days=1 → first check on 19 Mar counts one business day → escalate).
        elapsed = business_days_between(se.started_at, now)
        if elapsed < cfg.required_days:
            continue

        overdue_by = max(0, elapsed - cfg.required_days)
        role = se.role

        if role is None:
            logger.warning(
                "Step escalation skipped: step execution has no role",
                extra={
                    "event": "workflow.deadline_check.escalation_skipped.no_role",
                    "step_execution_id": str(se.id),
                    "workflow_instance_id": str(wi.id),
                },
            )
            continue

        recipients = list(
            User.objects.filter(
                user_roles__role=role,
                is_active=True,
            ).distinct(),
        )
        if not recipients:
            logger.info(
                "Step escalation skipped: no active recipients for role",
                extra={
                    "event": "workflow.deadline_check.escalation_skipped.no_recipients",
                    "step_execution_id": str(se.id),
                    "workflow_instance_id": str(wi.id),
                    "role_id": str(role.id),
                },
            )
            continue

        application_number = None
        content_obj = wi.content_object
        if content_obj:
            application_number = getattr(content_obj, "application_number", None)

        workflow = wi.workflow
        step = se.step

        with transaction.atomic():
            event = StepEscalationEvent.objects.create(
                step_execution=se,
                workflow_instance=wi,
                workflow=workflow,
                step=step,
                role=role,
                # identity.Role currently only exposes `name`.
                # Snapshot it so dashboard/history remains stable if role names change later.
                role_name=getattr(role, "name", None),
                step_started_at=se.started_at,
                required_days=cfg.required_days,
                elapsed_business_days=elapsed,
                overdue_by_days=overdue_by,
                escalated_at=now,
            )

            recipient_objs = [
                StepEscalationRecipient(
                    event=event,
                    user=user,
                    user_email=user.email or "",
                    user_full_name=getattr(user, "full_name", "") or "",
                )
                for user in recipients
            ]
            StepEscalationRecipient.objects.bulk_create(recipient_objs)

        step_name_en = se.step_name_en or (step.step_name_en if step else "")
        step_name_ar = se.step_name_ar or (step.step_name_ar if step else "")

        create_bulk_notifications(
            users=recipients,
            notification_type=NotificationType.WORKFLOW_STEP_DEADLINE_EXCEEDED,
            related_object=wi,
            template_context={
                "workflow_name_en": workflow.name_en or "",
                "workflow_name_ar": workflow.name_ar or "",
                "step_name_en": step_name_en,
                "step_name_ar": step_name_ar,
                "required_days": cfg.required_days,
                "elapsed_days": elapsed,
                "overdue_by": overdue_by,
                "application_number": application_number,
            },
        )

        escalated += 1
        logger.info(
            "Step deadline escalated",
            extra={
                "event": "workflow.deadline_check.escalated",
                "step_execution_id": str(se.id),
                "workflow_instance_id": str(wi.id),
                "overdue_by_days": overdue_by,
                "recipients_count": len(recipients),
            },
        )

    logger.info(
        "Workflow step deadline check completed",
        extra={
            "event": "workflow.deadline_check.completed",
            "escalated_count": escalated,
        },
    )


@shared_task(
    bind=True,
    max_retries=3,
    ignore_result=True,
    name="workflow.tasks.export_external_entity_excel_parquet_async",
)
def export_external_entity_excel_parquet_async(
    self: object,
    application_id: str,
) -> None:
    """Async export for external-entity Excel final approval."""
    from applications.models import ExternalEntityExcelApplication
    from workflow.services import export_external_entity_excel_to_parquet

    try:
        application = ExternalEntityExcelApplication.objects.get(id=application_id)
    except ExternalEntityExcelApplication.DoesNotExist:
        logger.warning(
            "Parquet export task skipped: application not found",
            extra={
                "event": "workflow.parquet_export.task.skipped.application_not_found",
                "application_id": str(application_id),
            },
        )
        return

    logger.info(
        "Parquet export task started",
        extra={
            "event": "workflow.parquet_export.task.started",
            "application_id": str(application_id),
        },
    )
    export_external_entity_excel_to_parquet(application)
    logger.info(
        "Parquet export task completed",
        extra={
            "event": "workflow.parquet_export.task.completed",
            "application_id": str(application_id),
        },
    )
