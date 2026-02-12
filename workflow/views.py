"""Views for workflow app."""

from typing import Any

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

from identity.permissions import HasAccessContext
from workflow.filters import (
    ActionFilter,
    ContentWorkflowMappingFilter,
    StepFilter,
    WorkflowAssignedFilter,
    WorkflowReviewPoolFilter,
)
from workflow.models import (
    Action,
    ContentWorkflowMapping,
    Step,
    Workflow,
    WorkflowExecutionStatusChoices,
    WorkflowInstance,
)
from workflow.serializers import (
    ActionSerializer,
    ContentWorkflowMappingSerializer,
    StepSerializer,
    WorkflowActionSerializer,
    WorkflowAssignedDetailSerializer,
    WorkflowInstanceListSerializer,
    WorkflowInstanceSerializer,
    WorkflowReviewDetailSerializer,
    WorkflowSerializer,
)
from workflow.services import (
    claim_workflow_item,
    get_assigned_applications,
    get_review_pool,
    take_workflow_action,
    unclaim_workflow_item,
)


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
        return [IsSuperUser()]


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
        return [IsSuperUser()]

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

        return super().destroy(request, *args, **kwargs)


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
        return [IsSuperUser()]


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
        return [IsSuperUser()]

    def destroy(
        self: "StepDetailView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Override destroy to prevent deletion of initial steps."""
        instance = self.get_object()

        if instance.is_initial:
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

        return super().destroy(request, *args, **kwargs)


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
        return [IsSuperUser()]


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
        return [IsSuperUser()]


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
        return [IsSuperUser()]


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

        updated_instance = claim_workflow_item(workflow_instance, request.user)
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

        updated_instance = unclaim_workflow_item(workflow_instance, request.user)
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
        serializer = WorkflowActionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        workflow_instance = get_object_or_404(WorkflowInstance, pk=pk)
        updated_instance = take_workflow_action(
            workflow_instance,
            serializer.validated_data["action_id"],
            request.user,
            serializer.validated_data.get("notes"),
        )
        return Response(
            WorkflowInstanceSerializer(updated_instance).data,
            status=status.HTTP_200_OK,
        )
