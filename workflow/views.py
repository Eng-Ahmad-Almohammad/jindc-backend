"""Views for workflow app."""

import csv
import logging
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.db.models import Q, Subquery
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext_lazy as _
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import serializers, status
from rest_framework.generics import (
    ListAPIView,
    ListCreateAPIView,
    RetrieveAPIView,
    RetrieveUpdateAPIView,
    RetrieveUpdateDestroyAPIView,
)
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from identity.permissions import HasAccessContext, HasPermissionWithContext
from workflow.filters import (
    ActionFilter,
    ContentWorkflowMappingFilter,
    StepFilter,
    WorkflowAssignedFilter,
    WorkflowInstanceListFilter,
    WorkflowReviewPoolFilter,
    WorkflowStepDeadlineConfigFilter,
)
from workflow.models import (
    Action,
    ContentWorkflowMapping,
    Step,
    Workflow,
    WorkflowAudit,
    WorkflowExecutionStatusChoices,
    WorkflowInstance,
    WorkflowStepDeadlineConfig,
)
from workflow.serializers import (
    ActionSerializer,
    ContentWorkflowMappingSerializer,
    ReopenTargetStepSerializer,
    StepSerializer,
    WorkflowActionSerializer,
    WorkflowAssignedDetailSerializer,
    WorkflowAssignedDetailWithAuditSerializer,
    WorkflowAuditLogSerializer,
    WorkflowInstanceListSerializer,
    WorkflowInstanceSerializer,
    WorkflowReopenSerializer,
    WorkflowReviewDetailSerializer,
    WorkflowSerializer,
    WorkflowStepDeadlineConfigSerializer,
)
from workflow.services import (
    claim_workflow_item,
    get_assigned_applications,
    get_reopen_target_steps,
    get_review_pool,
    reopen_application_workflow,
    take_workflow_action,
    unclaim_workflow_item,
)

logger = logging.getLogger(__name__)


class IsSuperUser(BasePermission):
    """Permission class that checks if user is a superuser."""

    def has_permission(
        self: "IsSuperUser",
        request: Request,
        view: APIView,
    ) -> bool:
        """Check if user is a superuser."""
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_superuser,
        )


class WorkflowListCreateView(ListCreateAPIView):
    """List and create workflows.

    - GET /workflows/ -> list all workflows
    - POST /workflows/ -> create a new workflow
    """

    serializer_class = WorkflowSerializer
    pagination_class = LimitOffsetPagination
    queryset = Workflow.objects.all().order_by("-created_at")

    def get_permissions(self: "WorkflowListCreateView") -> list[BasePermission]:
        """Return permission instances - superuser only."""
        if self.request.method == "POST":
            return [IsSuperUser()]
        return [
            HasPermissionWithContext(
                "workflow.workflow.read_workflow",
                access_context="EMPLOYEE",
            ),
        ]

    def perform_create(
        self: "WorkflowListCreateView",
        serializer: WorkflowSerializer,
    ) -> None:
        """Create workflow and emit lifecycle log."""
        workflow = serializer.save()
        logger.info(
            "Workflow created",
            extra={
                "event": "workflow.view.workflow.created",
                "workflow_id": str(workflow.id),
                "actor_id": str(self.request.user.id),
            },
        )


class WorkflowDetailView(RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a workflow.

    - GET /workflows/<pk>/ -> retrieve workflow
    - PUT /workflows/<pk>/ -> update workflow
    - DELETE /workflows/<pk>/ -> delete workflow
    """

    serializer_class = WorkflowSerializer
    queryset = Workflow.objects.all()

    def get_permissions(self: "WorkflowDetailView") -> list[BasePermission]:
        """Return permission instances - superuser only."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "workflow.workflow.read_workflow",
                    access_context="EMPLOYEE",
                ),
            ]
        return [IsSuperUser()]

    def update(
        self: "WorkflowDetailView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Update workflow and emit lifecycle log."""
        response = super().update(request, *args, **kwargs)
        logger.info(
            "Workflow updated",
            extra={
                "event": "workflow.view.workflow.updated",
                "workflow_id": str(self.get_object().id),
                "actor_id": str(request.user.id),
            },
        )
        return response

    def destroy(
        self: "WorkflowDetailView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Override destroy to prevent deletion if there are active instances."""
        instance = self.get_object()

        # Check for active instances (submitted, active, or paused status)
        active_instances = WorkflowInstance.objects.filter(
            workflow=instance,
            status__in=[
                WorkflowExecutionStatusChoices.SUBMITTED,
                WorkflowExecutionStatusChoices.ACTIVE,
                WorkflowExecutionStatusChoices.PAUSED,
            ],
        ).exists()

        if active_instances:
            logger.warning(
                "Workflow delete blocked due to active instances",
                extra={
                    "event": "workflow.view.workflow.delete.blocked.active_instances",
                    "workflow_id": str(instance.id),
                },
            )
            raise serializers.ValidationError(
                {
                    "error": (
                        _(
                            "Cannot delete workflow with active instances. "
                            "Please complete, cancel, or delete all active workflow instances first.",
                        )
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        response = super().destroy(request, *args, **kwargs)
        logger.info(
            "Workflow deleted",
            extra={
                "event": "workflow.view.workflow.deleted",
                "workflow_id": str(instance.id),
                "actor_id": str(request.user.id),
            },
        )
        return response


class StepListCreateView(ListCreateAPIView):
    """List and create steps.

    - GET /steps/ -> list all steps
    - POST /steps/ -> create a new step
    """

    serializer_class = StepSerializer
    pagination_class = LimitOffsetPagination
    filterset_class = StepFilter
    filter_backends = [DjangoFilterBackend]
    queryset = Step.objects.all().order_by("-created_at")

    def get_permissions(self: "StepListCreateView") -> list[BasePermission]:
        """Return permission instances - superuser only."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "workflow.workflow.read_workflow",
                    access_context="EMPLOYEE",
                ),
            ]
        return [IsSuperUser()]

    def perform_create(self: "StepListCreateView", serializer: StepSerializer) -> None:
        """Create step and emit lifecycle log."""
        step = serializer.save()
        logger.info(
            "Workflow step created",
            extra={
                "event": "workflow.view.step.created",
                "step_id": str(step.id),
                "workflow_id": str(step.workflow_id),
                "actor_id": str(self.request.user.id),
            },
        )


class StepDetailView(RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a step.

    - GET /steps/<pk>/ -> retrieve step
    - PUT /steps/<pk>/ -> update step
    - DELETE /steps/<pk>/ -> delete step
    """

    serializer_class = StepSerializer
    queryset = Step.objects.all()

    def get_permissions(self: "StepDetailView") -> list[BasePermission]:
        """Return permission instances - superuser only."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "workflow.workflow.read_workflow",
                    access_context="EMPLOYEE",
                ),
            ]
        return [IsSuperUser()]

    def update(
        self: "StepDetailView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Update step and emit lifecycle log."""
        response = super().update(request, *args, **kwargs)
        logger.info(
            "Workflow step updated",
            extra={
                "event": "workflow.view.step.updated",
                "step_id": str(self.get_object().id),
                "actor_id": str(request.user.id),
            },
        )
        return response

    def destroy(
        self: "StepDetailView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Override destroy to prevent deletion of initial steps."""
        instance = self.get_object()

        if instance.is_initial:
            logger.warning(
                "Workflow step delete blocked for initial step",
                extra={
                    "event": "workflow.view.step.delete.blocked.initial_step",
                    "step_id": str(instance.id),
                    "workflow_id": str(instance.workflow_id),
                },
            )
            return Response(
                {
                    "error": (
                        _(
                            "Cannot delete initial step. "
                            "Please set another step as initial first.",
                        ),
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        response = super().destroy(request, *args, **kwargs)
        logger.info(
            "Workflow step deleted",
            extra={
                "event": "workflow.view.step.deleted",
                "step_id": str(instance.id),
                "actor_id": str(request.user.id),
            },
        )
        return response


class ActionListCreateView(ListCreateAPIView):
    """List and create actions.

    - GET /actions/ -> list all actions
    - POST /actions/ -> create a new action
    """

    serializer_class = ActionSerializer
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = ActionFilter
    queryset = Action.objects.all().order_by("-created_at")

    def get_permissions(self: "ActionListCreateView") -> list[BasePermission]:
        """Return permission instances - superuser only."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "workflow.workflow.read_workflow",
                    access_context="EMPLOYEE",
                ),
            ]
        return [IsSuperUser()]

    def perform_create(
        self: "ActionListCreateView",
        serializer: ActionSerializer,
    ) -> None:
        """Create action and emit lifecycle log."""
        action = serializer.save()
        logger.info(
            "Workflow action created",
            extra={
                "event": "workflow.view.action_definition.created",
                "action_id": str(action.id),
                "step_id": str(action.step_id),
                "actor_id": str(self.request.user.id),
            },
        )


class ActionDetailView(RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete an action.

    - GET /actions/<pk>/ -> retrieve action
    - PUT /actions/<pk>/ -> update action
    - DELETE /actions/<pk>/ -> delete action
    """

    serializer_class = ActionSerializer
    queryset = Action.objects.all()

    def get_permissions(self: "ActionDetailView") -> list[BasePermission]:
        """Return permission instances - superuser only."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "workflow.workflow.read_workflow",
                    access_context="EMPLOYEE",
                ),
            ]
        return [IsSuperUser()]

    def update(
        self: "ActionDetailView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Update action and emit lifecycle log."""
        response = super().update(request, *args, **kwargs)
        logger.info(
            "Workflow action updated",
            extra={
                "event": "workflow.view.action_definition.updated",
                "action_id": str(self.get_object().id),
                "actor_id": str(request.user.id),
            },
        )
        return response

    def destroy(
        self: "ActionDetailView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Delete action and emit lifecycle log."""
        instance = self.get_object()
        response = super().destroy(request, *args, **kwargs)
        logger.info(
            "Workflow action deleted",
            extra={
                "event": "workflow.view.action_definition.deleted",
                "action_id": str(instance.id),
                "actor_id": str(request.user.id),
            },
        )
        return response


class ContentWorkflowMappingListCreateView(ListAPIView):
    """List content workflow mappings.

    - GET /mappings/ -> list all mappings
    """

    serializer_class = ContentWorkflowMappingSerializer
    pagination_class = LimitOffsetPagination
    filterset_class = ContentWorkflowMappingFilter
    filter_backends = [DjangoFilterBackend]
    queryset = ContentWorkflowMapping.objects.all().order_by("-created_at")

    def get_permissions(
        self: "ContentWorkflowMappingListCreateView",
    ) -> list[BasePermission]:
        """Return permission instances - superuser only."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "workflow.workflow.read_workflow",
                    access_context="EMPLOYEE",
                ),
            ]
        return [IsSuperUser()]


class ContentWorkflowMappingDetailView(RetrieveUpdateAPIView):
    """Retrieve, update, or delete a content workflow mapping.

    - GET /mappings/<pk>/ -> retrieve mapping
    - PUT /mappings/<pk>/ -> update mapping
    """

    serializer_class = ContentWorkflowMappingSerializer
    queryset = ContentWorkflowMapping.objects.all()

    def get_permissions(
        self: "ContentWorkflowMappingDetailView",
    ) -> list[BasePermission]:
        """Return permission instances - superuser only."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "workflow.workflow.read_workflow",
                    access_context="EMPLOYEE",
                ),
            ]
        return [IsSuperUser()]

    def update(
        self: "ContentWorkflowMappingDetailView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Update mapping and emit lifecycle log."""
        response = super().update(request, *args, **kwargs)
        logger.info(
            "Content workflow mapping updated",
            extra={
                "event": "workflow.view.content_workflow_mapping.updated",
                "mapping_id": str(self.get_object().id),
                "actor_id": str(request.user.id),
            },
        )
        return response


class WorkflowReviewPoolView(ListAPIView):
    """List workflow instances available for review.

    Security by design:
    - User must be authenticated and have EMPLOYEE access context
    - No permission check needed - filtering is done by role-based step assignment
    - Only shows workflow instances where:
      - Current step's role matches one of the user's roles
      - Status is 'draft' or 'active'
      - Either unassigned or assigned to the current user

    Supported filters:
    - content_type: Filter by content type (e.g., 'kpi', 'dataset')
    - search: Search in content names (name_en, name_ar)
    - submitted_by: Filter by submitter user ID (ULID)
    """

    serializer_class = WorkflowInstanceListSerializer
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = WorkflowReviewPoolFilter

    def get_permissions(self: "WorkflowReviewPoolView") -> list[BasePermission]:
        """Require authentication and EMPLOYEE access context only.

        No permission check needed - the queryset is filtered by role-based
        step assignment, ensuring users only see applications they can review.
        """
        return [
            HasAccessContext(required_context="EMPLOYEE"),
        ]

    def get_queryset(self: "WorkflowReviewPoolView") -> Any:
        """Return review pool filtered by user's roles and current step roles.

        The get_review_pool function filters workflow instances where:
        - The current_step's role matches one of the user's roles
        - Status is 'draft' or 'active'
        - Either unassigned or assigned to the current user

        This ensures users only see applications they are authorized to review.
        """
        return get_review_pool(self.request.user)


class WorkflowReviewDetailView(RetrieveAPIView):
    """Get full details of a workflow instance for review.

    Shows complete content object details + workflow information.
    Reviewer can view this before claiming the application.

    Security:
    - User must be authenticated and have EMPLOYEE access context
    - Only shows instances user can review (filtered by role-based step assignment)
    """

    serializer_class = WorkflowReviewDetailSerializer

    def get_permissions(
        self: "WorkflowReviewDetailView",
    ) -> list[BasePermission]:
        """Require authentication and EMPLOYEE access context only."""
        return [
            HasAccessContext(required_context="EMPLOYEE"),
        ]

    def get_queryset(self: "WorkflowReviewDetailView") -> Any:
        """Only show instances user can review (same filtering as pool)."""
        return get_review_pool(self.request.user)


class WorkflowClaimView(APIView):
    """Claim a workflow instance for review.

    Security:
    - User must be authenticated and have EMPLOYEE access context
    - No permission check needed - security is enforced by role-based filtering
    - Only allows claiming instances the user can review (filtered by role-based step assignment)
    """

    def get_permissions(self: "WorkflowClaimView") -> list[BasePermission]:
        """Require authentication and EMPLOYEE access context only.

        No permission check needed - the claim_workflow_item service function
        validates that the user has the required role for the current step.
        """
        return [
            HasAccessContext(required_context="EMPLOYEE"),
        ]

    def post(
        self: "WorkflowClaimView",
        request: Request,
        pk: str,
    ) -> Response:
        """Claim workflow instance.

        Only allows claiming instances the user can review (filtered by role-based step assignment).
        The claim_workflow_item service function also validates role requirements.
        """
        # Only allow claiming instances from the user's review pool
        review_pool = get_review_pool(request.user)
        workflow_instance = get_object_or_404(review_pool, pk=pk)

        updated_instance = claim_workflow_item(
            workflow_instance,
            request.user,
            request=request,
        )
        logger.info(
            "Workflow claim request completed",
            extra={
                "event": "workflow.view.claim.completed",
                "workflow_instance_id": str(updated_instance.id),
                "actor_id": str(request.user.id),
            },
        )
        return Response(
            WorkflowInstanceSerializer(updated_instance).data,
            status=status.HTTP_200_OK,
        )


class WorkflowAssignedListView(ListAPIView):
    """List workflow instances assigned to the current user."""

    serializer_class = WorkflowInstanceListSerializer
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = WorkflowAssignedFilter

    def get_permissions(self: "WorkflowAssignedListView") -> list[BasePermission]:
        """Require authentication and EMPLOYEE access context only."""
        return [
            HasAccessContext(required_context="EMPLOYEE"),
        ]

    def get_queryset(self: "WorkflowAssignedListView") -> Any:
        """Return workflow instances assigned to the current user."""
        return get_assigned_applications(self.request.user)


class WorkflowAssignedDetailView(RetrieveAPIView):
    """Get full details for a workflow instance assigned to the current user."""

    serializer_class = WorkflowAssignedDetailSerializer

    def get_permissions(self: "WorkflowAssignedDetailView") -> list[BasePermission]:
        """Require authentication and EMPLOYEE access context only."""
        return [
            HasAccessContext(required_context="EMPLOYEE"),
        ]

    def get_queryset(self: "WorkflowAssignedDetailView") -> Any:
        """Only show instances assigned to the current user."""
        return get_assigned_applications(self.request.user)


class WorkflowInstanceListView(ListAPIView):
    """List application workflow instances (researcher + request-data).

    Requires EMPLOYEE context and workflow.workflowinstance.read_workflowinstance.
    Returns same list shape as review-pool (content_type_display, content_name_*, etc.).
    """

    serializer_class = WorkflowInstanceListSerializer
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = WorkflowInstanceListFilter

    def get_permissions(self: "WorkflowInstanceListView") -> list[BasePermission]:
        """Require EMPLOYEE and read_workflowinstance permission."""
        return [
            HasPermissionWithContext(
                "workflow.workflowinstance.read_workflowinstance",
                access_context="EMPLOYEE",
            ),
        ]

    def get_queryset(self: "WorkflowInstanceListView") -> Any:
        """Return application workflow instances (researcher + request-data) that still exist."""
        from applications.models import RequestDataApplication, ResearcherApplication

        rda_ct = ContentType.objects.get_for_model(RequestDataApplication)
        ra_ct = ContentType.objects.get_for_model(ResearcherApplication)

        # Exclude dangling WorkflowInstance rows after hard-deleting applications.
        return (
            WorkflowInstance.objects.filter(
                Q(
                    content_type=rda_ct,
                    object_id__in=Subquery(
                        RequestDataApplication.objects.values("id"),
                    ),
                )
                | Q(
                    content_type=ra_ct,
                    object_id__in=Subquery(
                        ResearcherApplication.objects.values("id"),
                    ),
                ),
            )
            .select_related(
                "workflow",
                "current_step",
                "submitted_by",
                "assigned_to",
            )
            .order_by("-last_activity")
        )


class WorkflowInstanceDetailView(RetrieveAPIView):
    """Get application workflow instance detail with audit trail (researcher + request-data).

    Same response shape as review-pool detail / assigned detail: content_object_detail,
    workflow info, notes, available_actions, plus audit_logs.
    Requires EMPLOYEE context and workflow.workflowinstance.read_workflowinstance.
    """

    serializer_class = WorkflowAssignedDetailWithAuditSerializer

    def get_permissions(self: "WorkflowInstanceDetailView") -> list[BasePermission]:
        """Require EMPLOYEE and read_workflowinstance permission."""
        return [
            HasPermissionWithContext(
                "workflow.workflowinstance.read_workflowinstance",
                access_context="EMPLOYEE",
            ),
        ]

    def get_queryset(self: "WorkflowInstanceDetailView") -> Any:
        """Return application workflow instances (researcher + request-data) that still exist."""
        from applications.models import RequestDataApplication, ResearcherApplication

        rda_ct = ContentType.objects.get_for_model(RequestDataApplication)
        ra_ct = ContentType.objects.get_for_model(ResearcherApplication)

        # Exclude dangling WorkflowInstance rows after hard-deleting applications.
        return (
            WorkflowInstance.objects.filter(
                Q(
                    content_type=rda_ct,
                    object_id__in=Subquery(
                        RequestDataApplication.objects.values("id"),
                    ),
                )
                | Q(
                    content_type=ra_ct,
                    object_id__in=Subquery(
                        ResearcherApplication.objects.values("id"),
                    ),
                ),
            )
            .select_related(
                "workflow",
                "current_step",
                "submitted_by",
                "assigned_to",
            )
            .order_by("-last_activity")
        )


class WorkflowUnclaimView(APIView):
    """Unclaim a workflow instance assigned to the current user."""

    def get_permissions(self: "WorkflowUnclaimView") -> list[BasePermission]:
        """Require authentication and EMPLOYEE access context only."""
        return [
            HasAccessContext(required_context="EMPLOYEE"),
        ]

    def post(
        self: "WorkflowUnclaimView",
        request: Request,
        pk: str,
    ) -> Response:
        """Unclaim workflow instance."""
        assigned_qs = get_assigned_applications(request.user)
        workflow_instance = get_object_or_404(assigned_qs, pk=pk)

        updated_instance = unclaim_workflow_item(
            workflow_instance,
            request.user,
            request=request,
        )
        logger.info(
            "Workflow unclaim request completed",
            extra={
                "event": "workflow.view.unclaim.completed",
                "workflow_instance_id": str(updated_instance.id),
                "actor_id": str(request.user.id),
            },
        )
        return Response(
            WorkflowInstanceSerializer(updated_instance).data,
            status=status.HTTP_200_OK,
        )


class WorkflowActionView(APIView):
    """Take an action on a workflow instance."""

    def get_permissions(self: "WorkflowActionView") -> list[BasePermission]:
        """Require workflow instance write permission."""
        return [
            HasAccessContext(required_context="EMPLOYEE"),
        ]

    def post(
        self: "WorkflowActionView",
        request: Request,
        pk: str,
    ) -> Response:
        """Execute workflow action."""
        workflow_instance = get_object_or_404(WorkflowInstance, pk=pk)
        serializer = WorkflowActionSerializer(
            data=request.data,
            context={"workflow_instance": workflow_instance},
        )
        serializer.is_valid(raise_exception=True)

        payload = {
            k: v
            for k, v in serializer.validated_data.items()
            if k not in ("action_id", "notes") and v
        }
        updated_instance = take_workflow_action(
            workflow_instance,
            serializer.validated_data["action_id"],
            request.user,
            serializer.validated_data.get("notes"),
            payload=payload or None,
            request=request,
        )
        logger.info(
            "Workflow action request completed",
            extra={
                "event": "workflow.view.action.completed",
                "workflow_instance_id": str(updated_instance.id),
                "actor_id": str(request.user.id),
                "action_execution_id": str(serializer.validated_data["action_id"]),
            },
        )
        return Response(
            WorkflowInstanceSerializer(updated_instance).data,
            status=status.HTTP_200_OK,
        )


class WorkflowAuditLogView(APIView):
    """Retrieve audit log for a content object.

    Returns all audit log entries for a specific content object (KPI, Dataset, etc.),
    identified by content_type and object_id.
    """

    serializer_class = WorkflowAuditLogSerializer

    def get_permissions(self: "WorkflowAuditLogView") -> list[BasePermission]:
        """Require employee context, but allow submitter and assigned reviewer."""
        return [
            HasAccessContext(required_context="EMPLOYEE"),
        ]

    def _get_audit_logs(
        self: "WorkflowAuditLogView",
        workflow_instance: WorkflowInstance,
    ) -> Any:
        """Get audit logs for the specified workflow instance."""
        return (
            WorkflowAudit.objects.filter(
                workflow_instance=workflow_instance,
            )
            .select_related(
                "actor",
                "action_execution",
                "target_step",
                "workflow_instance",
                "workflow_instance__submitted_by",
            )
            .prefetch_related(
                "action_execution__next_step",
            )
            .order_by("-timestamp")
        )

    def get(
        self: "WorkflowAuditLogView",
        request: Request,
        content_type: str,
        object_id: str,
    ) -> Response:
        """Get audit log for content object.

        Args:
            request: HTTP request object
            content_type: Content type model name (e.g., 'kpi', 'dataset', 'dashboard')
            object_id: Content object ID (ULID)

        Returns:
            Response with audit log entries for the content object
        """
        # Get ContentType
        try:
            content_type_obj = ContentType.objects.get(model=content_type.lower())
        except ContentType.DoesNotExist:
            logger.warning(
                "Workflow audit log request failed: invalid content type",
                extra={
                    "event": "workflow.view.audit_log.failed.invalid_content_type",
                    "content_type": content_type,
                    "object_id": str(object_id),
                },
            )
            return Response(
                {
                    "detail": _(
                        f"Invalid content type: {content_type}",
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Get workflow instance
        workflow_instance = (
            WorkflowInstance.objects.filter(
                content_type=content_type_obj,
                object_id=object_id,
            )
            .select_related(
                "submitted_by",
                "assigned_to",
            )
            .first()
        )

        if not workflow_instance:
            logger.warning(
                "Workflow audit log request failed: workflow instance not found",
                extra={
                    "event": "workflow.view.audit_log.failed.workflow_not_found",
                    "content_type": content_type.lower(),
                    "object_id": str(object_id),
                },
            )
            return Response(
                {
                    "detail": _(
                        "No workflow instance found for this content object.",
                    ),
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        # Get audit logs
        audit_logs = self._get_audit_logs(workflow_instance)
        serializer = WorkflowAuditLogSerializer(audit_logs, many=True)
        logger.info(
            "Workflow audit log retrieved",
            extra={
                "event": "workflow.view.audit_log.retrieved",
                "workflow_instance_id": str(workflow_instance.id),
                "entries_count": len(serializer.data),
            },
        )

        return Response(
            {
                "workflow_instance_id": str(workflow_instance.id),
                "content_type": workflow_instance.content_type.model,
                "object_id": workflow_instance.object_id,
                "status": workflow_instance.status,
                "audit_logs": serializer.data,
            },
            status=status.HTTP_200_OK,
        )


class StepDeadlineConfigListCreateView(ListCreateAPIView):
    """List and create step deadline configurations.

    - GET  /step-deadline-config/ -> list all deadline configs
    - POST /step-deadline-config/ -> create a new deadline config
    """

    serializer_class = WorkflowStepDeadlineConfigSerializer
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = WorkflowStepDeadlineConfigFilter

    def get_permissions(
        self: "StepDeadlineConfigListCreateView",
    ) -> list[BasePermission]:
        """Require EMPLOYEE + write_workflowstepdeadlineconfig permission."""
        return [
            HasPermissionWithContext(
                "workflow.workflowstepdeadlineconfig.write_workflowstepdeadlineconfig",
                access_context="EMPLOYEE",
            ),
        ]

    def get_queryset(self: "StepDeadlineConfigListCreateView") -> Any:
        """Return all deadline configs ordered by creation date."""
        return (
            WorkflowStepDeadlineConfig.objects.select_related("workflow", "step")
            .all()
            .order_by("-created_at")
        )

    def perform_create(
        self: "StepDeadlineConfigListCreateView",
        serializer: WorkflowStepDeadlineConfigSerializer,
    ) -> None:
        """Persist config and write centralized audit entry."""
        instance = serializer.save()
        audit_log(
            actor=self.request.user,
            action="created",
            module=AuditModuleChoices.WORKFLOW_STEP_DEADLINE_CONFIG,
            request=self.request,
            content_object=instance,
            data_after=build_audit_snapshot(instance),
        )


class StepDeadlineConfigExportCsvView(APIView):
    """Download step deadline settings as CSV (workflow/service + step + days)."""

    def get_permissions(
        self: "StepDeadlineConfigExportCsvView",
    ) -> list[BasePermission]:
        """Require EMPLOYEE + dedicated export permission (separate from write)."""
        return [
            HasPermissionWithContext(
                "workflow.workflowstepdeadlineconfig.export_workflowstepdeadlineconfig",
                access_context="EMPLOYEE",
            ),
        ]

    def get(self: "StepDeadlineConfigExportCsvView", request: Request) -> HttpResponse:
        """Return CSV: service (workflow) names, step names, required business days."""
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (
            'attachment; filename="workflow_step_deadline_configs.csv"'
        )
        response.write("\ufeff")

        writer = csv.writer(response)
        writer.writerow(
            [
                "service_name_en",
                "service_name_ar",
                "step_name_en",
                "step_name_ar",
                "required_days",
            ],
        )

        configs = WorkflowStepDeadlineConfig.objects.select_related(
            "workflow",
            "step",
            "step__role",
        ).order_by(
            "workflow__name_en",
            "workflow__name_ar",
            "workflow__id",
            "step__is_initial",
            "step__id",
        )

        for cfg in configs:
            workflow = cfg.workflow
            step = cfg.step
            writer.writerow(
                [
                    workflow.name_en or "",
                    workflow.name_ar or "",
                    step.name_en or "",
                    step.name_ar or "",
                    cfg.required_days,
                ],
            )

        return response


class WorkflowReopenTargetsView(APIView):
    """List eligible StepExecution targets for reopening a workflow instance."""

    def get_permissions(self: "WorkflowReopenTargetsView") -> list[BasePermission]:
        """Require EMPLOYEE and reopen permission."""
        return [
            HasPermissionWithContext(
                "workflow.workflowinstance.reopen_workflowinstance",
                access_context="EMPLOYEE",
            ),
        ]

    def get(
        self: "WorkflowReopenTargetsView",
        request: Request,
        pk: str,
    ) -> Response:
        """Return eligible steps to reopen to."""
        workflow_instance = get_object_or_404(WorkflowInstance, pk=pk)

        # Guard against dangling WorkflowInstance rows after hard-deleting applications.
        from applications.models import RequestDataApplication, ResearcherApplication

        content_object = workflow_instance.content_object
        if not isinstance(
            content_object,
            (ResearcherApplication, RequestDataApplication),
        ):
            logger.warning(
                "Workflow reopen targets failed: underlying application missing",
                extra={
                    "event": "workflow.view.reopen_targets.failed.application_missing",
                    "workflow_instance_id": str(workflow_instance.id),
                },
            )
            return Response(
                {
                    "detail": _(
                        "Cannot reopen because the underlying application no longer exists.",
                    ),
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        if workflow_instance.status not in (
            WorkflowExecutionStatusChoices.COMPLETED,
            WorkflowExecutionStatusChoices.REJECTED,
        ):
            logger.warning(
                "Workflow reopen targets failed: invalid workflow status",
                extra={
                    "event": "workflow.view.reopen_targets.failed.invalid_status",
                    "workflow_instance_id": str(workflow_instance.id),
                    "status": workflow_instance.status,
                },
            )
            return Response(
                {"detail": _("Only completed or rejected workflows can be reopened.")},
                status=status.HTTP_400_BAD_REQUEST,
            )

        steps = get_reopen_target_steps(workflow_instance)
        serializer = ReopenTargetStepSerializer(steps, many=True)
        logger.info(
            "Workflow reopen targets retrieved",
            extra={
                "event": "workflow.view.reopen_targets.retrieved",
                "workflow_instance_id": str(workflow_instance.id),
                "targets_count": len(serializer.data),
            },
        )
        return Response(serializer.data, status=status.HTTP_200_OK)


class StepDeadlineConfigDetailView(RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a step deadline configuration.

    - GET    /step-deadline-config/<pk>/ -> retrieve config
    - PUT    /step-deadline-config/<pk>/ -> full update config
    - PATCH  /step-deadline-config/<pk>/ -> partial update config
    - DELETE /step-deadline-config/<pk>/ -> delete config
    """

    serializer_class = WorkflowStepDeadlineConfigSerializer

    def get_permissions(self: "StepDeadlineConfigDetailView") -> list[BasePermission]:
        """Require EMPLOYEE + write_workflowstepdeadlineconfig permission."""
        return [
            HasPermissionWithContext(
                "workflow.workflowstepdeadlineconfig.write_workflowstepdeadlineconfig",
                access_context="EMPLOYEE",
            ),
        ]

    def get_queryset(self: "StepDeadlineConfigDetailView") -> Any:
        """Return all deadline configs."""
        return WorkflowStepDeadlineConfig.objects.select_related(
            "workflow",
            "step",
        ).all()

    def update(
        self: "StepDeadlineConfigDetailView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Update config and log field-level diff to centralized audit."""
        instance = self.get_object()
        snapshot_before = build_audit_snapshot(instance)
        response = super().update(request, *args, **kwargs)
        instance.refresh_from_db()
        data_before, data_after = diff_snapshots(
            snapshot_before,
            build_audit_snapshot(instance),
        )
        audit_log(
            actor=request.user,
            action="updated",
            module=AuditModuleChoices.WORKFLOW_STEP_DEADLINE_CONFIG,
            request=request,
            content_object=instance,
            data_before=data_before,
            data_after=data_after,
        )
        return response

    def destroy(
        self: "StepDeadlineConfigDetailView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Delete config after recording audit snapshot."""
        instance = self.get_object()
        snapshot_before = build_audit_snapshot(instance)
        audit_log(
            actor=request.user,
            action="deleted",
            module=AuditModuleChoices.WORKFLOW_STEP_DEADLINE_CONFIG,
            request=request,
            content_object=instance,
            data_before=snapshot_before,
        )
        return super().destroy(request, *args, **kwargs)


class WorkflowReopenView(APIView):
    """Reopen a terminal application workflow to a chosen review step."""

    def get_permissions(self: "WorkflowReopenView") -> list[BasePermission]:
        """Require EMPLOYEE and reopen permission."""
        return [
            HasPermissionWithContext(
                "workflow.workflowinstance.reopen_workflowinstance",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "WorkflowReopenView",
        request: Request,
        pk: str,
    ) -> Response:
        """Reopen workflow instance to a chosen step."""
        workflow_instance = get_object_or_404(WorkflowInstance, pk=pk)

        # Guard against dangling WorkflowInstance rows after hard-deleting applications.
        from applications.models import RequestDataApplication, ResearcherApplication

        content_object = workflow_instance.content_object
        if not isinstance(
            content_object,
            (ResearcherApplication, RequestDataApplication),
        ):
            logger.warning(
                "Workflow reopen request failed: underlying application missing",
                extra={
                    "event": "workflow.view.reopen.failed.application_missing",
                    "workflow_instance_id": str(workflow_instance.id),
                },
            )
            return Response(
                {
                    "detail": _(
                        "Cannot reopen because the underlying application no longer exists.",
                    ),
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = WorkflowReopenSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated_instance = reopen_application_workflow(
            workflow_instance,
            serializer.validated_data["target_step_execution_id"],
            request.user,
            notes=serializer.validated_data.get("notes", ""),
            request=request,
        )
        logger.info(
            "Workflow reopen request completed",
            extra={
                "event": "workflow.view.reopen.completed",
                "workflow_instance_id": str(updated_instance.id),
                "actor_id": str(request.user.id),
                "target_step_execution_id": str(
                    serializer.validated_data["target_step_execution_id"],
                ),
            },
        )
        return Response(
            WorkflowInstanceSerializer(updated_instance).data,
            status=status.HTTP_200_OK,
        )
