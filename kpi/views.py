"""Views for kpi app API endpoints."""

import logging
from datetime import datetime
from typing import Any, Dict, Optional, Type

from django.contrib.contenttypes.models import ContentType
from django.db.models import Count, Q
from django.utils.translation import gettext_lazy as _
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import (
    ListAPIView,
    ListCreateAPIView,
    RetrieveAPIView,
    RetrieveUpdateDestroyAPIView,
    UpdateAPIView,
)
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import Serializer
from rest_framework.views import APIView

from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from content.models import ContentNode, Governorate, MainPage
from identity.permissions import HasPermissionWithContext
from kpi.models import KPI, GovernorateKPI, KPIPlacement, KPIWithTrends, KPIWithTrendsPlacement
from workflow.models import WorkflowExecutionStatusChoices
from workflow.services import (
    create_kpi_version_for_update,
    create_kpi_with_trends_version_for_update,
    submit_content_to_workflow,
)
from workflow.utils import (
    check_active_workflow_in_version_chain,
    get_latest_published_versions,
    get_workflow_instance_for_content,
)

from .filters import (
    GovernorateKPIAdminFilter,
    GovernorateKPIFilter,
    KPIAdminFilter,
    KPIFilter,
    KPIWithTrendsAdminFilter,
)
from .serializers import KPIWithTrendsPublicSerializer  # noqa: F401
from .serializers import TopicsPublicResponseSerializer  # noqa: F401
from .serializers import (  # noqa: F401
    AvailablePlacementsResponseSerializer,
    GovernorateKPIAdminDetailSerializer,
    GovernorateKPIAdminListSerializer,
    GovernorateKPICreateUpdateSerializer,
    GovernorateKPIListSerializer,
    KPIAdminDetailSerializer,
    KPIAdminListSerializer,
    KPIAdminRefreshSerializer,
    KPICreateUpdateSerializer,
    KPIListSerializer,
    KPIWithTrendsAvailablePlacementsResponseSerializer,
    KPIWithTrendsCreateUpdateSerializer,
    KPIWithTrendsDetailSerializer,
    KPIWithTrendsListSerializer,
)
from .utils import (
    extract_kpi_value_from_chart,
    extract_trend_data_from_chart,
    get_placements_queryset,
    update_kpi_with_trends_cache,
    validate_place_params,
)

logger = logging.getLogger(__name__)


class KPIListView(ListAPIView):
    """Public API for listing KPIs with optional place-based filtering.

    Returns all KPIs by default, or filtered by place if provided.
    Uses cached DB values for fast response.
    """

    serializer_class = KPIListSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = KPIFilter
    permission_classes = [AllowAny]

    def get_queryset(self: "KPIListView") -> Any:
        """Return only latest published KPI versions."""
        queryset = get_latest_published_versions(KPI)
        return queryset.prefetch_related("placements__content_type").order_by(
            "-created_at",
        )


class GovernorateKPIListView(ListAPIView):
    """Public API for listing Governorate KPIs.

    Returns all non-archived Governorate KPIs, using cached values.
    """

    serializer_class = GovernorateKPIListSerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend]
    filterset_class = GovernorateKPIFilter
    pagination_class = LimitOffsetPagination

    def get_queryset(self: "GovernorateKPIListView") -> Any:
        """Return all non-archived GovernorateKPIs (no workflow publishing required)."""
        return GovernorateKPI.objects.filter(is_archived=False).order_by("-created_at")


# ============================================================
# =============== Admin Views (Fast, Cached DB Values) ======
# ============================================================


class KPIAdminListCreateView(ListCreateAPIView):
    """Admin view for listing and creating KPIs.

    Uses cached DB values for fast response. No Superset calls.
    Requires EMPLOYEE context with appropriate permissions.

    Supports:
    - Pagination: limit/offset (default limit: 20)
    - Filtering: refresh_period, place, id
    - Search: name_en, name_ar, description_en, description_ar, superset_chart_id
    """

    queryset = (
        KPI.objects.filter(is_archived=False)
        .prefetch_related("placements__content_type")
        .order_by("-created_at")
    )
    serializer_class = KPIAdminListSerializer
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = KPIAdminFilter

    def get_permissions(
        self: "KPIAdminListCreateView",
    ) -> list[BasePermission]:
        """Return permission classes based on HTTP method."""
        if self.request.method == "GET":
            # List action
            return [
                HasPermissionWithContext(
                    "kpi.kpi.read_kpi",
                    access_context="EMPLOYEE",
                ),
            ]
        elif self.request.method == "POST":
            # Create action
            return [
                HasPermissionWithContext(
                    "kpi.kpi.write_kpi",
                    access_context="EMPLOYEE",
                ),
            ]
        # For any other method, use default permissions
        return super().get_permissions()

    def get_serializer_class(self: "KPIAdminListCreateView") -> Type[Serializer]:
        """Return appropriate serializer based on HTTP method."""
        if self.request.method == "POST":
            return KPICreateUpdateSerializer
        return KPIAdminListSerializer

    def create(
        self: "KPIAdminListCreateView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Create a new KPI."""
        serializer = self.get_serializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        kpi = serializer.save()
        logger.info(
            "KPI created",
            extra={
                "event": "kpi.kpi.created",
                "kpi_id": str(kpi.id),
                "superset_chart_id": kpi.superset_chart_id,
                "refresh_period": kpi.refresh_period,
            },
        )

        audit_log(
            actor=request.user,
            action="created",
            module=AuditModuleChoices.KPI,
            request=request,
            content_object=kpi,
            data_after=build_audit_snapshot(kpi),
        )
        detail_serializer = KPIAdminDetailSerializer(kpi)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)


class GovernorateKPIAdminListCreateView(ListCreateAPIView):
    """Admin view for listing and creating Governorate KPIs.

    Uses cached DB values (cached_value) and Superset big-number charts.
    Requires EMPLOYEE context with same permissions as KPI.
    """

    queryset = GovernorateKPI.objects.filter(is_archived=False).order_by("-created_at")
    serializer_class = GovernorateKPIAdminListSerializer
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = GovernorateKPIAdminFilter

    def get_permissions(
        self: "GovernorateKPIAdminListCreateView",
    ) -> list[BasePermission]:
        """Return permission classes based on HTTP method."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "kpi.kpi.read_kpi",
                    access_context="EMPLOYEE",
                ),
            ]
        elif self.request.method == "POST":
            return [
                HasPermissionWithContext(
                    "kpi.kpi.write_kpi",
                    access_context="EMPLOYEE",
                ),
            ]
        return super().get_permissions()

    def get_serializer_class(
        self: "GovernorateKPIAdminListCreateView",
    ) -> Type[Serializer]:
        """Return appropriate serializer based on HTTP method."""
        if self.request.method == "POST":
            return GovernorateKPICreateUpdateSerializer
        return GovernorateKPIAdminListSerializer

    def create(
        self: "GovernorateKPIAdminListCreateView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Create a new Governorate KPI."""
        serializer = self.get_serializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        governorate_kpi = serializer.save()
        logger.info(
            "Governorate KPI created",
            extra={
                "event": "kpi.governorate_kpi.created",
                "governorate_kpi_id": str(governorate_kpi.id),
                "superset_chart_id": governorate_kpi.superset_chart_id,
                "refresh_period": governorate_kpi.refresh_period,
            },
        )

        audit_log(
            actor=request.user,
            action="created",
            module=AuditModuleChoices.GOVERNORATE_KPI,
            request=request,
            content_object=governorate_kpi,
            data_after=build_audit_snapshot(governorate_kpi),
        )
        detail_serializer = GovernorateKPIAdminDetailSerializer(governorate_kpi)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)


class KPIAdminRetrieveUpdateDestroyView(RetrieveUpdateDestroyAPIView):
    """Admin view for retrieving, updating, or deleting a specific KPI.

    Uses cached DB values for fast response. No Superset calls.
    Requires EMPLOYEE context with appropriate permissions.
    """

    queryset = KPI.objects.all().prefetch_related("placements__content_type")
    serializer_class = KPIAdminDetailSerializer
    lookup_field = "id"

    def get_permissions(
        self: "KPIAdminRetrieveUpdateDestroyView",
    ) -> list[BasePermission]:
        """Return permission classes based on action."""
        if self.request.method == "GET":
            # Retrieve action
            return [
                HasPermissionWithContext(
                    "kpi.kpi.read_kpi",
                    access_context="EMPLOYEE",
                ),
            ]
        elif self.request.method in ["PUT", "PATCH", "DELETE"]:
            return [
                HasPermissionWithContext(
                    "kpi.kpi.write_kpi",
                    access_context="EMPLOYEE",
                ),
            ]
        # For any other action (including destroy), deny access
        return super().get_permissions()

    def get_serializer_class(
        self: "KPIAdminRetrieveUpdateDestroyView",
    ) -> Type[Serializer]:
        """Return appropriate serializer based on HTTP method."""
        if self.request.method in ["PUT", "PATCH"]:
            return KPICreateUpdateSerializer
        return KPIAdminDetailSerializer

    def update(
        self: "KPIAdminRetrieveUpdateDestroyView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Update a KPI."""
        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        workflow_instance = get_workflow_instance_for_content(KPI, str(instance.id))

        if workflow_instance:
            if workflow_instance.status == WorkflowExecutionStatusChoices.COMPLETED:
                serializer = self.get_serializer(
                    instance,
                    data=request.data,
                    partial=partial,
                    context={"request": request},
                )
                serializer.is_valid(raise_exception=True)

                new_kpi = create_kpi_version_for_update(
                    instance,
                    request.user,
                    serializer.validated_data,
                    request=request,
                )
                logger.info(
                    "KPI version created from published KPI update",
                    extra={
                        "event": "kpi.kpi.version_created_for_update",
                        "source_kpi_id": str(instance.id),
                        "new_kpi_id": str(new_kpi.id),
                    },
                )
                detail_serializer = KPIAdminDetailSerializer(new_kpi)
                return Response(detail_serializer.data, status=status.HTTP_200_OK)

            if workflow_instance.status in [
                WorkflowExecutionStatusChoices.SUBMITTED,
                WorkflowExecutionStatusChoices.ACTIVE,
                WorkflowExecutionStatusChoices.PAUSED,
            ]:
                logger.warning(
                    "KPI update blocked by active workflow",
                    extra={
                        "event": "kpi.kpi.update.blocked.workflow_active",
                        "kpi_id": str(instance.id),
                        "workflow_status": workflow_instance.status,
                    },
                )
                raise ValidationError(
                    {
                        "detail": _(
                            "Cannot update KPI while it is in workflow review. "
                            "Withdraw or cancel the workflow first.",
                        ),
                    },
                    code="workflow_active",
                )

        serializer = self.get_serializer(
            instance,
            data=request.data,
            partial=partial,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        _snapshot_before = build_audit_snapshot(instance)
        updated_instance = serializer.save()
        _db, _da = diff_snapshots(
            _snapshot_before,
            build_audit_snapshot(updated_instance),
        )
        logger.info(
            "KPI updated",
            extra={
                "event": "kpi.kpi.updated",
                "kpi_id": str(updated_instance.id),
                "changed_fields_count": len(_da),
            },
        )

        audit_log(
            actor=request.user,
            action="updated",
            module=AuditModuleChoices.KPI,
            request=request,
            content_object=updated_instance,
            data_before=_db,
            data_after=_da,
        )
        detail_serializer = KPIAdminDetailSerializer(updated_instance)
        return Response(detail_serializer.data)

    def destroy(
        self: "KPIAdminRetrieveUpdateDestroyView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Delete KPI only when workflow is in draft or not created.

        Prevents deletion of published versions if any version in the chain
        is submitted, active, or paused.
        """
        instance = self.get_object()
        workflow_instance = get_workflow_instance_for_content(KPI, str(instance.id))

        # Check if this specific instance is in active workflow
        if workflow_instance and workflow_instance.status in [
            WorkflowExecutionStatusChoices.SUBMITTED,
            WorkflowExecutionStatusChoices.ACTIVE,
            WorkflowExecutionStatusChoices.PAUSED,
        ]:
            logger.warning(
                "KPI delete blocked by active workflow",
                extra={
                    "event": "kpi.kpi.delete.blocked.workflow_active",
                    "kpi_id": str(instance.id),
                    "workflow_status": workflow_instance.status,
                },
            )
            raise ValidationError(
                _(
                    "Cannot delete KPI while it is in workflow review. "
                    "Cancel or withdraw the workflow first.",
                ),
                code="workflow_active",
            )

        # If this is a published version, check if any version in chain is under review
        if (
            workflow_instance
            and workflow_instance.status == WorkflowExecutionStatusChoices.COMPLETED
        ):
            blocking_instance = check_active_workflow_in_version_chain(instance)
            if blocking_instance:
                logger.warning(
                    "KPI delete blocked by active newer version in workflow",
                    extra={
                        "event": "kpi.kpi.delete.blocked.active_version_in_chain",
                        "kpi_id": str(instance.id),
                    },
                )
                raise ValidationError(
                    _(
                        "Cannot delete published KPI version while a newer version "
                        "is in workflow review. Cancel or withdraw the newer version's workflow first.",
                    ),
                    code="active_version_in_chain",
                )

        audit_log(
            actor=request.user,
            action="deleted",
            module=AuditModuleChoices.KPI,
            request=request,
            content_object=instance,
            data_before=build_audit_snapshot(instance),
        )
        logger.info(
            "KPI deleted",
            extra={
                "event": "kpi.kpi.deleted",
                "kpi_id": str(instance.id),
            },
        )
        return super().destroy(request, *args, **kwargs)


class GovernorateKPIAdminRetrieveUpdateDestroyView(RetrieveUpdateDestroyAPIView):
    """Admin view for retrieving, updating, or deleting a specific Governorate KPI.

    Uses cached DB values only; same permission model as KPI.
    """

    queryset = GovernorateKPI.objects.all()
    serializer_class = GovernorateKPIAdminDetailSerializer
    lookup_field = "id"

    def get_permissions(
        self: "GovernorateKPIAdminRetrieveUpdateDestroyView",
    ) -> list[BasePermission]:
        """Return permission classes based on action."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "kpi.kpi.read_kpi",
                    access_context="EMPLOYEE",
                ),
            ]
        elif self.request.method in ["PUT", "PATCH", "DELETE"]:
            return [
                HasPermissionWithContext(
                    "kpi.kpi.write_kpi",
                    access_context="EMPLOYEE",
                ),
            ]
        return super().get_permissions()

    def get_serializer_class(
        self: "GovernorateKPIAdminRetrieveUpdateDestroyView",
    ) -> Type[Serializer]:
        """Return appropriate serializer based on HTTP method."""
        if self.request.method in ["PUT", "PATCH"]:
            return GovernorateKPICreateUpdateSerializer
        return GovernorateKPIAdminDetailSerializer

    def update(
        self: "GovernorateKPIAdminRetrieveUpdateDestroyView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Update Governorate KPI."""
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(
            instance,
            data=request.data,
            partial=partial,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        _snapshot_before = build_audit_snapshot(instance)
        updated_instance = serializer.save()
        _db, _da = diff_snapshots(
            _snapshot_before,
            build_audit_snapshot(updated_instance),
        )
        logger.info(
            "Governorate KPI updated",
            extra={
                "event": "kpi.governorate_kpi.updated",
                "governorate_kpi_id": str(updated_instance.id),
                "changed_fields_count": len(_da),
            },
        )

        audit_log(
            actor=request.user,
            action="updated",
            module=AuditModuleChoices.GOVERNORATE_KPI,
            request=request,
            content_object=updated_instance,
            data_before=_db,
            data_after=_da,
        )
        detail_serializer = GovernorateKPIAdminDetailSerializer(updated_instance)
        return Response(detail_serializer.data)


class KPISubmitToWorkflowView(APIView):
    """Submit KPI to workflow."""

    def get_permissions(self: "KPISubmitToWorkflowView") -> list[BasePermission]:
        """Require KPI write permission."""
        return [
            HasPermissionWithContext(
                "kpi.kpi.write_kpi",
                access_context="EMPLOYEE",
            ),
        ]

    def post(self: "KPISubmitToWorkflowView", request: Request, id: str) -> Response:
        """Submit a KPI to workflow."""
        kpi = KPI.objects.filter(id=id).first()
        if not kpi:
            logger.warning(
                "KPI workflow submit failed: KPI not found",
                extra={
                    "event": "kpi.kpi.workflow_submit.failed.not_found",
                    "kpi_id": str(id),
                },
            )
            raise ValidationError(
                {"id": [_("KPI not found.")]},
                code="not_found",
            )

        # Check object-level permissions (e.g., IsOwnerOrReadOnly)
        self.check_object_permissions(request, kpi)

        submit_content_to_workflow(kpi, request.user, request=request)
        logger.info(
            "KPI submitted to workflow",
            extra={
                "event": "kpi.kpi.workflow_submitted",
                "kpi_id": str(kpi.id),
            },
        )
        audit_log(
            actor=request.user,
            action="submitted_to_workflow",
            module=AuditModuleChoices.KPI,
            request=request,
            content_object=kpi,
            data_after=build_audit_snapshot(kpi),
        )
        return Response(
            {"detail": _("KPI submitted to workflow successfully.")},
            status=status.HTTP_201_CREATED,
        )


class KPIWithTrendsSubmitToWorkflowView(APIView):
    """Submit KPI With Trends to workflow."""

    def get_permissions(
        self: "KPIWithTrendsSubmitToWorkflowView",
    ) -> list[BasePermission]:
        """Require KPI With Trends write permission."""
        return [
            HasPermissionWithContext(
                "kpi.kpiwithtrends.write_kpiwithtrends",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "KPIWithTrendsSubmitToWorkflowView",
        request: Request,
        id: str,
    ) -> Response:
        """Submit a KPI With Trends to workflow."""
        kpi_with_trends = KPIWithTrends.objects.filter(id=id).first()
        if not kpi_with_trends:
            logger.warning(
                "KPI With Trends workflow submit failed: object not found",
                extra={
                    "event": "kpi.kpi_with_trends.workflow_submit.failed.not_found",
                    "kpi_with_trends_id": str(id),
                },
            )
            raise ValidationError(
                {"id": [_("KPI With Trends not found.")]},
                code="not_found",
            )

        # Check object-level permissions (e.g., IsOwnerOrReadOnly)
        self.check_object_permissions(request, kpi_with_trends)

        submit_content_to_workflow(kpi_with_trends, request.user, request=request)
        logger.info(
            "KPI With Trends submitted to workflow",
            extra={
                "event": "kpi.kpi_with_trends.workflow_submitted",
                "kpi_with_trends_id": str(kpi_with_trends.id),
            },
        )
        audit_log(
            actor=request.user,
            action="submitted_to_workflow",
            module=AuditModuleChoices.KPI_WITH_TRENDS,
            request=request,
            content_object=kpi_with_trends,
            data_after=build_audit_snapshot(kpi_with_trends),
        )
        return Response(
            {"detail": _("KPI With Trends submitted to workflow successfully.")},
            status=status.HTTP_201_CREATED,
        )


class KPIAdminPreviewView(RetrieveAPIView):
    """Admin view for previewing real-time KPI value from Superset without updating.

    Fetches current value from Superset chart (not cached) for preview only.
    Does not update the KPI snapshot.
    Requires EMPLOYEE context with appropriate permissions.
    """

    queryset = KPI.objects.all()
    lookup_field = "id"

    def get_permissions(
        self: "KPIAdminPreviewView",
    ) -> list[BasePermission]:
        """Return permission classes for this view."""
        return [
            HasPermissionWithContext(
                "kpi.kpi.read_kpi",
                access_context="EMPLOYEE",
            ),
        ]

    def get(
        self: "KPIAdminPreviewView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Get real-time value from Superset for preview (does not update KPI)."""
        kpi = self.get_object()

        try:
            value = extract_kpi_value_from_chart(kpi.superset_chart_id)
            return Response(
                {
                    "id": str(kpi.id),
                    "name_en": kpi.name_en,
                    "name_ar": kpi.name_ar,
                    "superset_chart_id": kpi.superset_chart_id,
                    "preview_value": str(value) if value is not None else None,
                    "cached_current_value": (
                        str(kpi.current_value)
                        if kpi.current_value is not None
                        else None
                    ),
                    "cached_previous_value": (
                        str(kpi.previous_value)
                        if kpi.previous_value is not None
                        else None
                    ),
                    "last_snapshot_date": (
                        kpi.last_snapshot_date.isoformat()
                        if kpi.last_snapshot_date
                        else None
                    ),
                },
                status=status.HTTP_200_OK,
            )
        except Exception as exc:
            logger.error(f"Failed to preview KPI: {exc}")
            raise ValidationError(
                _(
                    "Failed to preview KPI, it could be a technical issue or the chart is deleted.",
                ),
                code="chart_could_be_deleted",
            )


class KPIAdminRefreshView(UpdateAPIView):
    """Admin view for refreshing KPI snapshot from Superset.

    Purpose: Force refresh from Superset when query is updated or manual refresh is needed.

    Behavior:
    - If save_current_as_previous=true: Move current_value → previous_value, then fetch new → current_value
    - If save_current_as_previous=false: Only fetch new → current_value (previous_value unchanged)
    - Updates last_snapshot_date when save_current_as_previous=true

    Request body:
    {
        "save_current_as_previous": true  // Default: true. If false, only updates current_value
    }

    Use cases:
    - save_current_as_previous=true: Normal refresh (snapshot update)
    - save_current_as_previous=false: Just sync current value from Superset without affecting previous

    Note: For manual correction of previous_value, use the update endpoint instead.

    Only allows PUT requests (not PATCH).
    Requires EMPLOYEE context with appropriate permissions.
    """

    queryset = KPI.objects.all()
    lookup_field = "id"
    http_method_names = ["put"]  # Only allow PUT, not PATCH
    serializer_class = KPIAdminRefreshSerializer

    def get_permissions(
        self: "KPIAdminRefreshView",
    ) -> list[BasePermission]:
        """Return permission classes for this view."""
        return [
            HasPermissionWithContext(
                "kpi.kpi.write_kpi",
                access_context="EMPLOYEE",
            ),
        ]

    def put(
        self: "KPIAdminRefreshView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Refresh KPI snapshot from Superset.

        If save_current_as_previous is true, moves current_value to previous_value before fetching new value.
        If false, only updates current_value without touching previous_value.
        """
        # get_object() will automatically handle 404 if KPI doesn't exist
        kpi = self.get_object()

        # Validate request body
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        save_current_as_previous = serializer.validated_data.get(
            "save_current_as_previous",
            True,
        )

        try:
            # Fetch new value from Superset
            new_value = extract_kpi_value_from_chart(kpi.superset_chart_id)

            if new_value is None:
                raise ValidationError(
                    _(
                        "Failed to refresh KPI snapshot, it could be a technical issue or the chart is deleted.",
                    ),
                    code="chart_could_be_deleted",
                )

            # Handle previous_value based on flag
            if save_current_as_previous:
                # Move current to previous (normal snapshot behavior)
                kpi.previous_value = kpi.current_value
            # else: Keep previous_value unchanged (just update current)

            # Set new value as current_value
            kpi.current_value = new_value

            # Update snapshot date only if this is a real snapshot (save_current_as_previous=true)
            # This ensures automatic periodic jobs can correctly determine when last snapshot occurred
            if save_current_as_previous:
                kpi.last_snapshot_date = datetime.now()
            # If save_current_as_previous=false, don't update last_snapshot_date
            # because this is just a sync, not a snapshot

            # Save the KPI
            kpi.save()

            # Return updated KPI using admin detail serializer
            detail_serializer = KPIAdminDetailSerializer(kpi)
            return Response(
                detail_serializer.data,
                status=status.HTTP_200_OK,
            )

        except ValidationError:
            # Re-raise validation errors as-is
            raise
        except Exception as exc:
            logger.error(f"Failed to refresh KPI {kpi.id}: {exc}")
            raise ValidationError(
                _(
                    "Failed to refresh KPI snapshot, it could be a technical issue or the chart is deleted.",
                ),
                code="chart_could_be_deleted",
            )


class KPIAdminAvailablePlacementsView(APIView):
    """Admin view for getting all available placements.

    Returns only placements that have less than 12 KPIs, so frontend can show
    only available options in the wizard.
    """

    def get_permissions(
        self: "KPIAdminAvailablePlacementsView",
    ) -> list[BasePermission]:
        """Return permission classes for this view."""
        return [
            HasPermissionWithContext(
                "kpi.kpi.write_kpi",
                access_context="EMPLOYEE",
            ),
        ]

    def get(self: "KPIAdminAvailablePlacementsView", request: Request) -> Response:
        """Get all available placements grouped by type.

        Response:
        {
            "main": [
                {
                    "id": "...",
                    "name_en": "Main Page",
                    "name_ar": "الصفحة الرئيسية",
                    "current_count": 5,
                    "available": true,
                    "max_allowed": 12
                }
            ],
            "governorates": [
                {
                    "id": "01JDQKGOV000000000001",
                    "name_en": "Amman",
                    "name_ar": "عمان",
                    "current_count": 8,
                    "available": true,
                    "max_allowed": 12
                }
            ],
            "topics": [...],
            "sections": [...            ]
        }
        """
        result = {
            "main": [],
            "governorates": [],
            "topics": [],
            "sections": [],
        }

        # Get main page
        main_page = MainPage.objects.first()
        if main_page:
            main_ct = ContentType.objects.get_for_model(MainPage)
            main_count = (
                KPIPlacement.objects.filter(
                    content_type=main_ct,
                    object_id=str(main_page.id),
                )
                .values("kpi")
                .distinct()
                .count()
            )

            if main_count < 12:
                result["main"].append(
                    {
                        "id": str(main_page.id),
                        "name_en": "Main Page",
                        "name_ar": "الصفحة الرئيسية",
                        "current_count": main_count,
                        "available": True,
                        "max_allowed": 12,
                    },
                )

        # Get governorates
        gov_ct = ContentType.objects.get_for_model(Governorate)
        for governorate in Governorate.objects.all():
            gov_count = (
                KPIPlacement.objects.filter(
                    content_type=gov_ct,
                    object_id=str(governorate.id),
                )
                .values("kpi")
                .distinct()
                .count()
            )

            if gov_count < 12:
                result["governorates"].append(
                    {
                        "id": str(governorate.id),
                        "name_en": governorate.name_en,
                        "name_ar": governorate.name_ar,
                        "current_count": gov_count,
                        "available": True,
                        "max_allowed": 12,
                    },
                )

        # Get topics
        topic_ct = ContentType.objects.get_for_model(ContentNode)
        topics = ContentNode.objects.filter(type="topic")
        for topic in topics:
            topic_count = (
                KPIPlacement.objects.filter(
                    content_type=topic_ct,
                    object_id=str(topic.id),
                )
                .values("kpi")
                .distinct()
                .count()
            )

            if topic_count < 12:
                result["topics"].append(
                    {
                        "id": str(topic.id),
                        "name_en": topic.name_en,
                        "name_ar": topic.name_ar,
                        "current_count": topic_count,
                        "available": True,
                        "max_allowed": 12,
                    },
                )

        # Get sections
        section_ct = ContentType.objects.get_for_model(ContentNode)
        sections = ContentNode.objects.filter(type="section")
        for section in sections:
            section_count = (
                KPIPlacement.objects.filter(
                    content_type=section_ct,
                    object_id=str(section.id),
                )
                .values("kpi")
                .distinct()
                .count()
            )

            if section_count < 12:
                result["sections"].append(
                    {
                        "id": str(section.id),
                        "name_en": section.name_en,
                        "name_ar": section.name_ar,
                        "current_count": section_count,
                        "available": True,
                        "max_allowed": 12,
                    },
                )

        # Serialize and return
        response_serializer = AvailablePlacementsResponseSerializer(data=result)
        response_serializer.is_valid(raise_exception=True)

        return Response(
            response_serializer.validated_data,
            status=status.HTTP_200_OK,
        )


# ============================================================
# =============== KPI With Trends Admin Views ===============
# ============================================================


class KPIWithTrendsAdminListCreateView(ListCreateAPIView):
    """Admin view for listing and creating KPI With Trends.

    Uses cached DB values for fast response. No Superset calls.
    Requires EMPLOYEE context with appropriate permissions.

    Business Rules:
    - Main Page and Governorate: Can only have placements with topics (type="topic")
    - Topic detail pages: Can only have placements with sections (type="section")
      where the section's parent is the topic

    Supports:
    - Pagination: limit/offset (default limit: 20)
    - Search: name_en, name_ar, description_en, description_ar, superset_chart_id
    - Filtering by place, topic_id, and search
    """

    queryset = (
        KPIWithTrends.objects.filter(is_archived=False)
        .prefetch_related("placements__content_type", "placements__topic")
        .order_by("-created_at")
    )
    serializer_class = KPIWithTrendsListSerializer
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = KPIWithTrendsAdminFilter
    throttle_classes = []

    def get_permissions(
        self: "KPIWithTrendsAdminListCreateView",
    ) -> list[BasePermission]:
        """Return permission classes based on HTTP method."""
        if self.request.method == "GET":
            # List action
            return [
                HasPermissionWithContext(
                    "kpi.kpiwithtrends.read_kpiwithtrends",
                    access_context="EMPLOYEE",
                ),
            ]
        elif self.request.method == "POST":
            # Create action
            return [
                HasPermissionWithContext(
                    "kpi.kpiwithtrends.write_kpiwithtrends",
                    access_context="EMPLOYEE",
                ),
            ]
        # For any other method, use default permissions
        return super().get_permissions()

    def get_serializer_class(
        self: "KPIWithTrendsAdminListCreateView",
    ) -> Type[Serializer]:
        """Return appropriate serializer based on HTTP method."""
        if self.request.method == "POST":
            return KPIWithTrendsCreateUpdateSerializer
        return KPIWithTrendsListSerializer

    def create(
        self: "KPIWithTrendsAdminListCreateView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Create a new KPI With Trends."""
        serializer = self.get_serializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        kpi_with_trends = serializer.save()
        logger.info(
            "KPI With Trends created",
            extra={
                "event": "kpi.kpi_with_trends.created",
                "kpi_with_trends_id": str(kpi_with_trends.id),
                "superset_chart_id": kpi_with_trends.superset_chart_id,
            },
        )

        audit_log(
            actor=request.user,
            action="created",
            module=AuditModuleChoices.KPI_WITH_TRENDS,
            request=request,
            content_object=kpi_with_trends,
            data_after=build_audit_snapshot(kpi_with_trends),
        )
        detail_serializer = KPIWithTrendsDetailSerializer(kpi_with_trends)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)


class KPIWithTrendsAdminRetrieveUpdateDestroyView(RetrieveUpdateDestroyAPIView):
    """Admin view for retrieving, updating, or deleting a specific KPI With Trends.

    Uses cached DB values for fast response. No Superset calls.
    Requires EMPLOYEE context with appropriate permissions.

    Business Rules (enforced during update):
    - Main Page and Governorate: Can only have placements with topics (type="topic")
    - Topic detail pages: Can only have placements with sections (type="section")
      where the section's parent is the topic

    When updating, the serializer validates placements according to these business rules.
    """

    queryset = KPIWithTrends.objects.all().prefetch_related(
        "placements__content_type",
        "placements__topic",
    )
    serializer_class = KPIWithTrendsDetailSerializer
    lookup_field = "id"
    throttle_classes = []

    def get_permissions(
        self: "KPIWithTrendsAdminRetrieveUpdateDestroyView",
    ) -> list[BasePermission]:
        """Return permission classes based on action."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "kpi.kpiwithtrends.read_kpiwithtrends",
                    access_context="EMPLOYEE",
                ),
            ]
        elif self.request.method in ["PUT", "PATCH", "DELETE"]:
            return [
                HasPermissionWithContext(
                    "kpi.kpiwithtrends.write_kpiwithtrends",
                    access_context="EMPLOYEE",
                ),
            ]
        # For any other action, deny access
        return super().get_permissions()

    def get_serializer_class(
        self: "KPIWithTrendsAdminRetrieveUpdateDestroyView",
    ) -> Type[Serializer]:
        """Return appropriate serializer based on HTTP method."""
        if self.request.method in ["PUT", "PATCH"]:
            return KPIWithTrendsCreateUpdateSerializer
        return KPIWithTrendsDetailSerializer

    def update(
        self: "KPIWithTrendsAdminRetrieveUpdateDestroyView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Update a KPI With Trends."""
        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        workflow_instance = get_workflow_instance_for_content(
            KPIWithTrends,
            str(instance.id),
        )

        if workflow_instance:
            if workflow_instance.status == WorkflowExecutionStatusChoices.COMPLETED:
                serializer = self.get_serializer(
                    instance,
                    data=request.data,
                    partial=partial,
                    context={"request": request},
                )
                serializer.is_valid(raise_exception=True)

                new_kpi_with_trends = create_kpi_with_trends_version_for_update(
                    instance,
                    request.user,
                    serializer.validated_data,
                    request=request,
                )
                logger.info(
                    "KPI With Trends version created from published update",
                    extra={
                        "event": "kpi.kpi_with_trends.version_created_for_update",
                        "source_kpi_with_trends_id": str(instance.id),
                        "new_kpi_with_trends_id": str(new_kpi_with_trends.id),
                    },
                )
                detail_serializer = KPIWithTrendsDetailSerializer(
                    new_kpi_with_trends,
                )
                return Response(
                    detail_serializer.data,
                    status=status.HTTP_200_OK,
                )

            if workflow_instance.status in [
                WorkflowExecutionStatusChoices.SUBMITTED,
                WorkflowExecutionStatusChoices.ACTIVE,
                WorkflowExecutionStatusChoices.PAUSED,
            ]:
                logger.warning(
                    "KPI With Trends update blocked by active workflow",
                    extra={
                        "event": "kpi.kpi_with_trends.update.blocked.workflow_active",
                        "kpi_with_trends_id": str(instance.id),
                        "workflow_status": workflow_instance.status,
                    },
                )
                raise ValidationError(
                    {
                        "detail": _(
                            "Cannot update KPI With Trends while it is in workflow review. "
                            "Withdraw or cancel the workflow first.",
                        ),
                    },
                    code="workflow_active",
                )

        serializer = self.get_serializer(
            instance,
            data=request.data,
            partial=partial,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        _snapshot_before = build_audit_snapshot(instance)
        updated_instance = serializer.save()
        _db, _da = diff_snapshots(
            _snapshot_before,
            build_audit_snapshot(updated_instance),
        )
        logger.info(
            "KPI With Trends updated",
            extra={
                "event": "kpi.kpi_with_trends.updated",
                "kpi_with_trends_id": str(updated_instance.id),
                "changed_fields_count": len(_da),
            },
        )

        audit_log(
            actor=request.user,
            action="updated",
            module=AuditModuleChoices.KPI_WITH_TRENDS,
            request=request,
            content_object=updated_instance,
            data_before=_db,
            data_after=_da,
        )
        detail_serializer = KPIWithTrendsDetailSerializer(updated_instance)
        return Response(detail_serializer.data)

    def destroy(
        self: "KPIWithTrendsAdminRetrieveUpdateDestroyView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Delete KPI With Trends only when workflow is in draft or not created.

        Prevents deletion of published versions if any version in the chain
        is submitted, active, or paused.
        """
        instance = self.get_object()
        workflow_instance = get_workflow_instance_for_content(
            KPIWithTrends,
            str(instance.id),
        )

        # Check if this specific instance is in active workflow
        if workflow_instance and workflow_instance.status in [
            WorkflowExecutionStatusChoices.SUBMITTED,
            WorkflowExecutionStatusChoices.ACTIVE,
            WorkflowExecutionStatusChoices.PAUSED,
        ]:
            raise ValidationError(
                _(
                    "Cannot delete KPI With Trends while it is in workflow review. "
                    "Cancel or withdraw the workflow first.",
                ),
                code="workflow_active",
            )

        # If this is a published version, check if any version in chain is under review
        if (
            workflow_instance
            and workflow_instance.status == WorkflowExecutionStatusChoices.COMPLETED
        ):
            blocking_instance = check_active_workflow_in_version_chain(instance)
            if blocking_instance:
                raise ValidationError(
                    _(
                        "Cannot delete published KPI With Trends version while a newer version "
                        "is in workflow review. Cancel or withdraw the newer version's workflow first.",
                    ),
                    code="active_version_in_chain",
                )

        audit_log(
            actor=request.user,
            action="deleted",
            module=AuditModuleChoices.KPI_WITH_TRENDS,
            request=request,
            content_object=instance,
            data_before=build_audit_snapshot(instance),
        )
        return super().destroy(request, *args, **kwargs)


class KPIWithTrendsAdminAvailableTopicsView(APIView):
    """Admin view for listing topics that have at least one KPI With Trends placement.

    This endpoint is useful for populating dropdowns in the frontend.
    Returns unique topics that have KPIWithTrends placements.

    Requires EMPLOYEE context with appropriate permissions.
    """

    throttle_classes = []

    def get_permissions(
        self: "KPIWithTrendsAdminAvailableTopicsView",
    ) -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "kpi.kpiwithtrends.read_kpiwithtrends",
                access_context="EMPLOYEE",
            ),
        ]

    def get(
        self: "KPIWithTrendsAdminAvailableTopicsView",
        request: Request,
    ) -> Response:
        """Return list of topics and sections that have published KPI With Trends placements."""
        # Get only published KPI With Trends IDs
        published_kpi_with_trends = get_latest_published_versions(KPIWithTrends)
        published_ids = list(published_kpi_with_trends.values_list("id", flat=True))

        if not published_ids:
            return Response(
                {
                    "topics": [],
                    "sections": [],
                },
                status=status.HTTP_200_OK,
            )

        # Get all unique topic/section IDs from placements with published KPI With Trends
        topic_ids = (
            KPIWithTrendsPlacement.objects.filter(
                kpi_with_trends_id__in=published_ids,
            )
            .values_list(
                "topic_id",
                flat=True,
            )
            .distinct()
        )

        # Get topics and sections separately
        topics = ContentNode.objects.filter(
            id__in=topic_ids,
            type="topic",
        ).order_by("name_en")

        sections = ContentNode.objects.filter(
            id__in=topic_ids,
            type="section",
        ).order_by("name_en")

        # Serialize topics and sections separately
        topics_data = [
            {
                "id": str(topic.id),
                "type": "topic",
                "name_en": topic.name_en,
                "name_ar": topic.name_ar,
            }
            for topic in topics
        ]

        sections_data = [
            {
                "id": str(section.id),
                "type": "section",
                "name_en": section.name_en,
                "name_ar": section.name_ar,
            }
            for section in sections
        ]

        return Response(
            {
                "topics": topics_data,
                "sections": sections_data,
            },
            status=status.HTTP_200_OK,
        )


class KPIWithTrendsAdminAvailablePlacementsView(APIView):
    """Admin view for listing available (place, topic) combinations for KPI With Trends.

    Returns places (main page and governorates) with their available topics.
    A topic is available for a place if the (place, topic) combination has less than 8 KPIs.

    Note: For Main Page and Governorate pages, we show topics.
    For Topic detail pages, sections are shown (handled separately).

    This endpoint is useful for populating placement selection in the frontend.
    The response is grouped by place, making it easy for users to:
    1. Select a place (main page or governorate)
    2. See which topics are available for that place
    3. Select a topic

    Requires EMPLOYEE context with appropriate permissions.
    """

    throttle_classes = []

    def get_permissions(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
    ) -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "kpi.kpiwithtrends.read_kpiwithtrends",
                access_context="EMPLOYEE",
            ),
        ]

    def _build_topic_dict(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
        topic: ContentNode,
        current_count: int,
    ) -> dict:
        """Build topic dictionary."""
        return {
            "id": str(topic.id),
            "type": "topic",
            "name_en": topic.name_en,
            "name_ar": topic.name_ar,
            "current_count": current_count,
            "available": True,
            "max_allowed": 8,
        }

    def _build_section_dict(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
        section: ContentNode,
        current_count: int,
    ) -> dict:
        """Build section dictionary."""
        return {
            "id": str(section.id),
            "type": "section",
            "name_en": section.name_en,
            "name_ar": section.name_ar,
            "current_count": current_count,
            "available": True,
            "max_allowed": 8,
        }

    def _get_placements_for_main_and_govs(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
        mainpage_ct: ContentType,
        gov_ct: ContentType,
        main_page: MainPage | None,
        all_governorates: list[Governorate],
        topic_ids: list[str],
    ) -> tuple[dict, dict]:
        """Get all placements for main page and governorates in bulk."""
        main_page_placements = {}
        gov_placements = {}

        if not main_page and not all_governorates:
            return main_page_placements, gov_placements

        # Get all placements in one query
        all_placements = (
            KPIWithTrendsPlacement.objects.filter(
                Q(content_type=mainpage_ct) | Q(content_type=gov_ct),
                topic_id__in=topic_ids,
            )
            .values("content_type_id", "object_id", "topic_id")
            .annotate(count=Count("id"))
        )

        # Organize by place
        for placement in all_placements:
            ct_id = placement["content_type_id"]
            obj_id = placement["object_id"]
            topic_id = placement["topic_id"]
            count = placement["count"]

            if ct_id == mainpage_ct.id and main_page and obj_id == str(main_page.id):
                main_page_placements[topic_id] = count
            elif ct_id == gov_ct.id:
                if obj_id not in gov_placements:
                    gov_placements[obj_id] = {}
                gov_placements[obj_id][topic_id] = count

        return main_page_placements, gov_placements

    def _get_placements_for_topics(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
        contentnode_ct: ContentType,
        topic_ids: list[str],
        section_ids: list[str],
    ) -> dict:
        """Get all placements for topics (where place=Topic) in bulk."""
        if not section_ids:
            return {}

        topic_placements = {}
        topic_section_placements = (
            KPIWithTrendsPlacement.objects.filter(
                content_type=contentnode_ct,
                object_id__in=topic_ids,
                topic_id__in=section_ids,
            )
            .values("object_id", "topic_id")
            .annotate(count=Count("id"))
        )

        for placement in topic_section_placements:
            topic_id_str = placement["object_id"]
            section_id = placement["topic_id"]
            count = placement["count"]
            if topic_id_str not in topic_placements:
                topic_placements[topic_id_str] = {}
            topic_placements[topic_id_str][section_id] = count

        return topic_placements

    def _process_main_page(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
        result: dict,
        main_page: MainPage,
        all_topics: list[ContentNode],
        main_page_placements: dict,
    ) -> None:
        """Process main page."""
        available_topics = [
            self._build_topic_dict(topic, main_page_placements.get(topic.id, 0))
            for topic in all_topics
            if main_page_placements.get(topic.id, 0) < 8
        ]
        if available_topics:
            result["main"] = {
                "id": str(main_page.id),
                "name_en": "Main Page",
                "name_ar": "الصفحة الرئيسية",
                "topics": available_topics,
            }

    def _process_governorates(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
        result: dict,
        all_topics: list[ContentNode],
        all_governorates: list[Governorate],
        gov_placements: dict,
    ) -> None:
        """Process governorates."""
        if "governorates" not in result:
            result["governorates"] = []
        for governorate in all_governorates:
            gov_id_str = str(governorate.id)
            gov_placements_for_gov = gov_placements.get(gov_id_str, {})
            available_topics = [
                self._build_topic_dict(topic, gov_placements_for_gov.get(topic.id, 0))
                for topic in all_topics
                if gov_placements_for_gov.get(topic.id, 0) < 8
            ]
            if available_topics:
                result["governorates"].append(
                    {
                        "id": gov_id_str,
                        "name_en": governorate.name_en,
                        "name_ar": governorate.name_ar,
                        "topics": available_topics,
                    },
                )

    def _process_topics_with_sections(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
        result: dict,
        all_topics: list[ContentNode],
        topic_ids: list[str],
        contentnode_ct: ContentType,
    ) -> None:
        """Process topics with their available sections."""
        if "topics" not in result:
            result["topics"] = []
        # Bulk fetch all sections for all topics in one query
        all_sections = list(
            ContentNode.objects.filter(
                type="section",
                parent_id__in=topic_ids,
            )
            .order_by("parent_id", "name_en")
            .only("id", "name_en", "name_ar", "parent_id"),
        )

        # Organize sections by topic
        sections_by_topic = {}
        for section in all_sections:
            parent_id = section.parent_id
            if parent_id not in sections_by_topic:
                sections_by_topic[parent_id] = []
            sections_by_topic[parent_id].append(section)

        # Bulk fetch all placements for topics (where place=Topic) in one query
        section_ids = [section.id for section in all_sections]
        topic_placements = self._get_placements_for_topics(
            contentnode_ct,
            [str(topic.id) for topic in all_topics],
            section_ids,
        )

        # Process Topics (showing their available sections)
        for topic in all_topics:
            sections = sections_by_topic.get(topic.id, [])
            if not sections:
                continue

            topic_id_str = str(topic.id)
            topic_placements_for_topic = topic_placements.get(topic_id_str, {})
            available_sections = [
                self._build_section_dict(
                    section,
                    topic_placements_for_topic.get(section.id, 0),
                )
                for section in sections
                if topic_placements_for_topic.get(section.id, 0) < 8
            ]

            if available_sections:
                result["topics"].append(
                    {
                        "id": topic_id_str,
                        "name_en": topic.name_en,
                        "name_ar": topic.name_ar,
                        "sections": available_sections,
                    },
                )

    def _process_main_page_filtered(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
        result: dict,
        all_topics: list[ContentNode],
        topic_ids: list[str],
        mainpage_ct: ContentType,
        gov_ct: ContentType,
    ) -> None:
        """Process main page when filtered."""
        main_page = MainPage.objects.first()
        if main_page:
            main_page_placements, _ = self._get_placements_for_main_and_govs(
                mainpage_ct,
                gov_ct,
                main_page,
                [],
                topic_ids,
            )
            self._process_main_page(result, main_page, all_topics, main_page_placements)

    def _process_governorates_filtered(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
        result: dict,
        all_topics: list[ContentNode],
        topic_ids: list[str],
        mainpage_ct: ContentType,
        gov_ct: ContentType,
        gov_code: str | None = None,
    ) -> None:
        """Process governorates when filtered."""
        governorates_qs = Governorate.objects.all()
        if gov_code:
            governorates_qs = governorates_qs.filter(code=gov_code)

        all_governorates = list(
            governorates_qs.order_by("name_en").only(
                "id",
                "name_en",
                "name_ar",
                "code",
            ),
        )

        if all_governorates:
            _, gov_placements = self._get_placements_for_main_and_govs(
                mainpage_ct,
                gov_ct,
                None,
                all_governorates,
                topic_ids,
            )
            self._process_governorates(
                result,
                all_topics,
                all_governorates,
                gov_placements,
            )

    def _process_topics_filtered(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
        result: dict,
        all_topics: list[ContentNode],
        topic_ids: list[str],
        contentnode_ct: ContentType,
    ) -> None:
        """Process topics when filtered."""
        self._process_topics_with_sections(
            result,
            all_topics,
            topic_ids,
            contentnode_ct,
        )

    def get(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
        request: Request,
    ) -> Response:
        """Return available (place, topic/section) combinations grouped by place.

        Query parameters:
        - place_type: Filter by place type - "main" (default), "gov", "topic", or "all"
        - gov_code: Governorate code to filter when `place_type=gov` (optional)

        Response structure:
        - main: Topics available for Main Page
        - governorates: Topics available for each Governorate
        - topics: Topics with their available sections (for Topic detail pages)
        """
        # Get filter parameter - default to "main" for better performance
        place_type = request.query_params.get("place_type", "main").lower()
        gov_code = request.query_params.get("gov_code")
        if gov_code:
            gov_code = gov_code.strip()

        result = {}

        # Get latest published topics only (same as content topic views)
        topic_queryset = (
            ContentNode.objects.filter(type="topic")
            .order_by("name_en")
            .only(
                "id",
                "name_en",
                "name_ar",
            )
        )
        topic_queryset = get_latest_published_versions(ContentNode, topic_queryset)
        all_topics = list(topic_queryset)
        topic_ids = [topic.id for topic in all_topics]

        if not topic_ids:
            # Return empty structure - serializer accepts missing fields
            return Response({}, status=status.HTTP_200_OK)

        # Get content types
        mainpage_ct = ContentType.objects.get_for_model(MainPage)
        gov_ct = ContentType.objects.get_for_model(Governorate)
        contentnode_ct = ContentType.objects.get_for_model(ContentNode)

        # Process based on place_type filter
        if place_type in ("all", "main"):
            self._process_main_page_filtered(
                result,
                all_topics,
                topic_ids,
                mainpage_ct,
                gov_ct,
            )

        if place_type in ("all", "gov"):
            self._process_governorates_filtered(
                result,
                all_topics,
                topic_ids,
                mainpage_ct,
                gov_ct,
                gov_code=gov_code,
            )

        if place_type in ("all", "topic"):
            self._process_topics_filtered(
                result,
                all_topics,
                topic_ids,
                contentnode_ct,
            )

        # Ensure result has proper structure for serializer
        # Only include fields that have data (serializer accepts missing fields)
        # The serializer expects: main (dict or None), governorates (list), topics (list)
        final_result = {}
        if "main" in result and result["main"]:
            final_result["main"] = result["main"]
        if "governorates" in result and result["governorates"]:
            final_result["governorates"] = result["governorates"]
        if "topics" in result and result["topics"]:
            final_result["topics"] = result["topics"]

        # Serialize and return
        response_serializer = KPIWithTrendsAvailablePlacementsResponseSerializer(
            data=final_result,
        )
        response_serializer.is_valid(raise_exception=True)

        return Response(
            response_serializer.validated_data,
            status=status.HTTP_200_OK,
        )


class KPIWithTrendsAdminPreviewChartView(APIView):
    """Admin view for previewing Superset chart data before creating a KPI With Trends.

    This endpoint allows users to preview live data from Superset during the creation process.
    Takes superset_chart_id as a query parameter and returns the data that would be cached.

    This endpoint is useful for:
    - Previewing what the data would look like before creating a KPI With Trends
    - Verifying that the Superset chart is accessible and returning data
    - Validating that the chart is of type "big_number"
    - Seeing the full time series before creating the record

    Requires EMPLOYEE context with appropriate permissions.
    """

    throttle_classes = []

    def get_permissions(
        self: "KPIWithTrendsAdminPreviewChartView",
    ) -> list[BasePermission]:
        """Return permission classes for this view."""
        return [
            HasPermissionWithContext(
                "kpi.kpiwithtrends.read_kpiwithtrends",
                access_context="EMPLOYEE",
            ),
        ]

    def _validate_chart_id(
        self: "KPIWithTrendsAdminPreviewChartView",
        superset_chart_id: Optional[str],
    ) -> int:
        """Validate and convert superset_chart_id to integer."""
        if not superset_chart_id:
            raise ValidationError(
                {
                    "superset_chart_id": [
                        _("This field is required."),
                    ],
                },
                code="required",
            )

        try:
            return int(superset_chart_id)
        except (ValueError, TypeError):
            raise ValidationError(
                {
                    "superset_chart_id": [
                        _("Must be a valid integer."),
                    ],
                },
                code="invalid",
            )

    def _validate_chart_type(
        self: "KPIWithTrendsAdminPreviewChartView",
        chart_id: int,
    ) -> Dict[str, Any]:
        """Validate chart exists and is of type 'big_number'."""
        try:
            from superset_integration.superset_client import SupersetClientManager

            chart_details = SupersetClientManager.get_chart_by_id(chart_id)
            chart_type = chart_details.get("viz_type")

            if chart_type != "big_number":
                raise ValidationError(
                    {
                        "superset_chart_id": [
                            _(
                                "Chart must be of type 'big_number'. "
                                "Found type: {chart_type}",
                            ).format(chart_type=chart_type),
                        ],
                    },
                    code="invalid_chart_type",
                )

            return chart_details
        except ValidationError:
            raise
        except Exception as exc:
            logger.error(
                "Failed to fetch chart details from Superset: %s",
                exc,
            )
            raise ValidationError(
                {
                    "superset_chart_id": [
                        _(
                            "Chart not found in Superset or could not be accessed.",
                        ),
                    ],
                },
                code="chart_not_found",
            ) from exc

    def _fetch_trend_data(
        self: "KPIWithTrendsAdminPreviewChartView",
        superset_chart_id: str,
    ) -> Dict[str, Any]:
        """Fetch trend data from Superset chart."""
        try:
            trend_data = extract_trend_data_from_chart(superset_chart_id)

            if trend_data is None:
                raise ValidationError(
                    {
                        "superset_chart_id": [
                            _(
                                "Failed to fetch chart data. "
                                "The chart may be deleted or have invalid query context.",
                            ),
                        ],
                    },
                    code="chart_data_fetch_failed",
                )

            return trend_data
        except ValidationError:
            raise
        except Exception as exc:
            logger.error(
                "Failed to preview chart data from Superset: %s",
                exc,
            )
            raise ValidationError(
                {
                    "superset_chart_id": [
                        _(
                            "Failed to fetch chart data. "
                            "It could be a technical issue or the chart is deleted.",
                        ),
                    ],
                },
                code="chart_data_fetch_failed",
            ) from exc

    def get(
        self: "KPIWithTrendsAdminPreviewChartView",
        request: Request,
    ) -> Response:
        """Get real-time trend data from Superset chart for preview.

        Query parameters:
        - superset_chart_id (required): The Superset chart ID to preview

        Returns preview data including current value, year, previous value, and trend points.
        """
        superset_chart_id = request.query_params.get("superset_chart_id")
        chart_id = self._validate_chart_id(superset_chart_id)
        chart_details = self._validate_chart_type(chart_id)
        trend_data = self._fetch_trend_data(superset_chart_id)

        return Response(
            {
                "superset_chart_id": superset_chart_id,
                "chart_name": chart_details.get("slice_name", ""),
                "preview_value": trend_data.get("current_value"),
                "preview_year": trend_data.get("year"),
                "preview_previous_value": trend_data.get("previous_value"),
                "preview_trend_points": trend_data.get("trend_points", []),
            },
            status=status.HTTP_200_OK,
        )


class KPIWithTrendsPublicDetailView(RetrieveAPIView):
    """Public API for retrieving detailed KPI With Trends data with real-time trend from Superset.

    Returns all public-safe data for a specific KPI With Trends and fetches real-time
    trend data from Superset to draw the trend line when user clicks on the KPI card.

    This endpoint:
    - Fetches real-time data from Superset (not cached)
    - Returns all public-safe fields (excludes superset_chart_id and admin-only fields)
    - Does not require authentication
    - Used when user clicks on a KPI card to see the full trend line
    - Only returns published latest versions of KPI With Trends
    """

    lookup_field = "id"
    permission_classes = [AllowAny]
    throttle_classes = []

    def get_queryset(self: "KPIWithTrendsPublicDetailView") -> Any:
        """Return only latest published KPI With Trends versions."""
        return get_latest_published_versions(KPIWithTrends)

    def get(
        self: "KPIWithTrendsPublicDetailView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Get KPI With Trends detail with real-time trend data from Superset."""
        kpi_with_trends = self.get_object()

        # Fetch real-time trend data from Superset
        trend_data = None
        try:
            trend_data = extract_trend_data_from_chart(
                kpi_with_trends.superset_chart_id,
            )
            # Update cache with fresh data if fetch succeeded
            if trend_data:
                update_kpi_with_trends_cache(kpi_with_trends, trend_data)
        except Exception as exc:
            logger.warning(
                "Failed to fetch trend data from Superset for KPI With Trends %s: %s",
                kpi_with_trends.id,
                exc,
            )
            # Continue with cached data if Superset fetch fails

        # Build response with public-safe data
        response_data = {
            "id": str(kpi_with_trends.id),
            "name_en": kpi_with_trends.name_en,
            "name_ar": kpi_with_trends.name_ar,
            "description_en": kpi_with_trends.description_en or None,
            "description_ar": kpi_with_trends.description_ar or None,
            "source_en": kpi_with_trends.source_en or None,
            "source_ar": kpi_with_trends.source_ar or None,
            "icon": kpi_with_trends.icon or None,
            "unit_en": kpi_with_trends.unit_en or None,
            "unit_ar": kpi_with_trends.unit_ar or None,
            "x_axis_label_en": kpi_with_trends.x_axis_label_en or None,
            "x_axis_label_ar": kpi_with_trends.x_axis_label_ar or None,
            "y_axis_label_en": kpi_with_trends.y_axis_label_en or None,
            "y_axis_label_ar": kpi_with_trends.y_axis_label_ar or None,
            "positive_change_color": kpi_with_trends.positive_change_color,
            "negative_change_color": kpi_with_trends.negative_change_color,
            # Cached values (fallback)
            "cached_value": (
                str(kpi_with_trends.cached_value)
                if kpi_with_trends.cached_value is not None
                else None
            ),
            "cached_year": kpi_with_trends.cached_year or None,
            "cached_trend_points": kpi_with_trends.cached_trend_points or [],
            "cached_trend_color": kpi_with_trends.cached_trend_color or None,
            # Real-time data from Superset (preferred)
            "current_value": (
                trend_data.get("current_value")
                if trend_data
                else (
                    str(kpi_with_trends.cached_value)
                    if kpi_with_trends.cached_value is not None
                    else None
                )
            ),
            "year": (
                trend_data.get("year") if trend_data else kpi_with_trends.cached_year
            ),
            "previous_value": trend_data.get("previous_value") if trend_data else None,
            "trend_points": (
                trend_data.get("trend_points", [])
                if trend_data
                else (kpi_with_trends.cached_trend_points or [])
            ),
        }

        return Response(
            response_data,
            status=status.HTTP_200_OK,
        )


class KPIWithTrendsPublicTopicsView(APIView):
    """Public API for listing topics that have KPI With Trends, filtered by place.

    Business Rules:
    - Main Page and Governorate: Only returns topics (type="topic"), not sections
    - Topic detail pages: Only returns sections (type="section") where parent is the topic

    Returns only basic topic/section information (id, names, description, icon).
    Does NOT include KPI data to save bandwidth.

    Query parameters:
    - place: "main", "gov", or "topic" (required)
    - place_id: ID of governorate or topic (required if place="gov" or place="topic")
    - gov_code: Code of governorate (optional, alternative to place_id when place="gov")

    Uses cached DB values for fast response. No authentication required.
    """

    permission_classes = [AllowAny]
    throttle_classes = []

    def get(
        self: "KPIWithTrendsPublicTopicsView",
        request: Request,
    ) -> Response:
        """Return topics that have KPI With Trends, filtered by place."""
        place = request.query_params.get("place")
        place_id = request.query_params.get("place_id")
        gov_code = request.query_params.get("gov_code")

        # Validate parameters
        place, place_id, gov_code = validate_place_params(place, place_id, gov_code)

        # Get placements for this place
        placements = self._get_placements_for_place(place, place_id, gov_code)
        if placements is None:
            return Response(
                {"topics": []},
                status=status.HTTP_200_OK,
            )

        # Get unique topics/sections from placements
        content_node_ids = placements.values_list("topic_id", flat=True).distinct()

        if not content_node_ids:
            return Response(
                {"topics": []},
                status=status.HTTP_200_OK,
            )

        # Build response based on place type
        topics_data = self._build_topics_data(place, content_node_ids)

        # Serialize and return
        response_serializer = TopicsPublicResponseSerializer(
            data={"topics": topics_data},
        )
        response_serializer.is_valid(raise_exception=True)

        return Response(
            response_serializer.validated_data,
            status=status.HTTP_200_OK,
        )

    def _get_placements_for_place(
        self: "KPIWithTrendsPublicTopicsView",
        place: str,
        place_id: str | None,
        gov_code: str | None,
    ) -> Any:
        """Get placements queryset based on place type, enforcing business rules.

        Only returns placements for published KPI With Trends.
        """
        # Get only published KPI With Trends IDs
        published_kpi_with_trends = get_latest_published_versions(KPIWithTrends)
        published_ids = list(published_kpi_with_trends.values_list("id", flat=True))

        if not published_ids:
            return KPIWithTrendsPlacement.objects.none()

        if place == "main" or place == "gov":
            placements = get_placements_queryset(place, place_id, gov_code=gov_code)
            # Business rule: Main Page and Governorate only have topics
            # Filter to only published KPI With Trends
            return placements.filter(
                topic__type="topic",
                kpi_with_trends_id__in=published_ids,
            )
        elif place == "topic":
            return self._get_topic_placements(place_id, published_ids)
        return None

    def _get_topic_placements(
        self: "KPIWithTrendsPublicTopicsView",
        place_id: str | None,
        published_ids: list[str],
    ) -> Any:
        """Get placements for topic detail page.

        Only returns placements for published KPI With Trends.
        """
        if not place_id:
            return None
        try:
            topic_node = ContentNode.objects.get(id=place_id, type="topic")
        except ContentNode.DoesNotExist:
            return None

        contentnode_ct = ContentType.objects.get_for_model(ContentNode)
        # Business rule: Topic detail pages only have sections where parent is the topic
        # Filter to only published KPI With Trends
        return KPIWithTrendsPlacement.objects.filter(
            content_type=contentnode_ct,
            object_id=place_id,
            topic__type="section",
            topic__parent_id=topic_node.id,
            kpi_with_trends_id__in=published_ids,
        )

    def _build_topics_data(
        self: "KPIWithTrendsPublicTopicsView",
        place: str,
        content_node_ids: Any,
    ) -> list[dict]:
        """Build topics data based on place type."""
        if place == "main" or place == "gov":
            return self._build_topics_data_for_main_gov(content_node_ids)
        elif place == "topic":
            return self._build_sections_data_for_topic(content_node_ids)
        return []

    def _build_topics_data_for_main_gov(
        self: "KPIWithTrendsPublicTopicsView",
        content_node_ids: Any,
    ) -> list[dict]:
        """Build topics data for Main Page and Governorate."""
        topics = (
            ContentNode.objects.filter(
                id__in=content_node_ids,
                type="topic",
            )
            .select_related("topic_meta")
            .prefetch_related(
                "children__section_meta",
            )
            .order_by("created_at")
        )

        topics_data = []
        for topic in topics:
            metadata = getattr(topic, "topic_meta", None)
            # Get sections for this topic (for display, not for KPI placement)
            topic_sections = topic.children.filter(type="section").order_by(
                "created_at",
            )
            sections_data = []
            for section in topic_sections:
                section_metadata = getattr(section, "section_meta", None)
                sections_data.append(
                    {
                        "id": str(section.id),
                        "name_en": section.name_en,
                        "name_ar": section.name_ar,
                        "description_en": section.description_en or None,
                        "description_ar": section.description_ar or None,
                        "icon": section_metadata.icon if section_metadata else None,
                    },
                )

            topics_data.append(
                {
                    "id": str(topic.id),
                    "name_en": topic.name_en,
                    "name_ar": topic.name_ar,
                    "description_en": topic.description_en or None,
                    "description_ar": topic.description_ar or None,
                    "icon": metadata.icon if metadata else None,
                    "sections": sections_data,
                },
            )
        return topics_data

    def _build_sections_data_for_topic(
        self: "KPIWithTrendsPublicTopicsView",
        content_node_ids: Any,
    ) -> list[dict]:
        """Build sections data for Topic detail page."""
        sections = (
            ContentNode.objects.filter(
                id__in=content_node_ids,
                type="section",
            )
            .select_related("section_meta")
            .order_by("created_at")
        )

        topics_data = []
        for section in sections:
            section_metadata = getattr(section, "section_meta", None)
            topics_data.append(
                {
                    "id": str(section.id),
                    "name_en": section.name_en,
                    "name_ar": section.name_ar,
                    "description_en": section.description_en or None,
                    "description_ar": section.description_ar or None,
                    "icon": section_metadata.icon if section_metadata else None,
                    "sections": [],  # Sections don't have nested sections
                },
            )
        return topics_data


class KPIWithTrendsPublicTopicKPIsView(APIView):
    """Public API for listing KPI With Trends for a specific topic or section, filtered by place.

    Business Rules:
    - Main Page and Governorate: topic_id must be a topic (type="topic")
    - Topic detail pages: topic_id must be a section (type="section") where parent is the topic

    Returns KPI With Trends data for a specific topic or section on a specific place.
    This endpoint is called after the user selects a topic or section from the list.

    Query parameters:
    - place: "main", "gov", or "topic" (required)
    - place_id: ID of governorate or topic (required if place="gov" or place="topic")
    - gov_code: Code of governorate (optional, alternative to place_id when place="gov")
    - topic_id: ID of the topic or section (required)
      - For 'main' and 'gov': must be a topic (type="topic")
      - For 'topic': must be a section (type="section") where parent is the topic

    Uses cached DB values for fast response. No authentication required.
    """

    permission_classes = [AllowAny]

    throttle_classes = []

    def get(
        self: "KPIWithTrendsPublicTopicKPIsView",
        request: Request,
    ) -> Response:
        """Return KPI With Trends for a specific topic or section, filtered by place."""
        place = request.query_params.get("place")
        place_id = request.query_params.get("place_id")
        gov_code = request.query_params.get("gov_code")
        topic_id = request.query_params.get("topic_id")

        # Validate topic_id
        if not topic_id:
            raise ValidationError(
                {
                    "topic_id": [
                        _("This field is required."),
                    ],
                },
                code="required",
            )

        # Validate place parameters
        place, place_id, gov_code = validate_place_params(place, place_id, gov_code)

        # Validate topic_id based on business rules
        self._validate_topic_id_for_place(place, place_id, topic_id)

        # Get placements for this topic and place
        placements = get_placements_queryset(
            place,
            place_id,
            topic_id=topic_id,
            gov_code=gov_code,
        )

        # Enforce business rules in query
        placements = self._apply_business_rules_to_placements(
            place,
            place_id,
            placements,
        )

        # Filter to only published KPI With Trends
        published_kpi_with_trends = get_latest_published_versions(KPIWithTrends)
        published_ids = list(published_kpi_with_trends.values_list("id", flat=True))

        if not published_ids:
            return Response(
                {"kpis": []},
                status=status.HTTP_200_OK,
            )

        # Filter placements to only include published KPI With Trends
        placements = placements.filter(kpi_with_trends_id__in=published_ids)

        # Extract KPIs from placements and get latest published versions
        kpi_ids = list(
            placements.values_list("kpi_with_trends_id", flat=True).distinct(),
        )
        kpis = list(
            published_kpi_with_trends.filter(id__in=kpi_ids).prefetch_related(
                "placements__content_type",
                "placements__topic",
            ),
        )

        # Serialize KPIs
        kpis_data = KPIWithTrendsPublicSerializer(kpis, many=True).data

        return Response(
            {"kpis": kpis_data},
            status=status.HTTP_200_OK,
        )

    def _validate_topic_id_for_place(
        self: "KPIWithTrendsPublicTopicKPIsView",
        place: str,
        place_id: str | None,
        topic_id: str,
    ) -> None:
        """Validate topic_id based on business rules."""
        try:
            content_node = ContentNode.objects.get(id=topic_id)
        except ContentNode.DoesNotExist:
            raise ValidationError(
                {
                    "topic_id": [
                        _(
                            f"ContentNode with id '{topic_id}' not found",
                        ),
                    ],
                },
                code="not_found",
            )

        if place == "main" or place == "gov":
            # Business rule: Main Page and Governorate can only have topics
            if content_node.type != "topic":
                raise ValidationError(
                    {
                        "topic_id": [
                            _(
                                f"For Main Page and Governorate, topic_id must be a topic "
                                f"(type='topic'), but found '{content_node.type}'",
                            ),
                        ],
                    },
                    code="invalid",
                )
        elif place == "topic":
            # Business rule: Topic detail pages can only have sections
            if content_node.type != "section":
                raise ValidationError(
                    {
                        "topic_id": [
                            _(
                                f"For Topic detail pages, topic_id must be a section "
                                f"(type='section'), but found '{content_node.type}'",
                            ),
                        ],
                    },
                    code="invalid",
                )
            # Business rule: Section's parent must be the topic (place_id)
            if not place_id:
                raise ValidationError(
                    {
                        "topic_id": [
                            _(
                                "place_id is required when place='topic' to validate section parent",
                            ),
                        ],
                    },
                    code="invalid",
                )
            if content_node.parent_id != place_id:
                raise ValidationError(
                    {
                        "topic_id": [
                            _(
                                f"Section with id '{topic_id}' must be a child of topic "
                                f"'{place_id}', but its parent is '{content_node.parent_id}'",
                            ),
                        ],
                    },
                    code="invalid",
                )

    def _apply_business_rules_to_placements(
        self: "KPIWithTrendsPublicTopicKPIsView",
        place: str,
        place_id: str | None,
        placements: Any,
    ) -> Any:
        """Apply business rules to placements queryset."""
        if place == "main" or place == "gov":
            # Business rule: Main Page and Governorate only have topics
            return placements.filter(topic__type="topic")
        elif place == "topic":
            # Business rule: Topic detail pages only have sections where parent is the topic
            if not place_id:
                return placements.none()
            try:
                topic_node = ContentNode.objects.get(id=place_id, type="topic")
            except ContentNode.DoesNotExist:
                return placements.none()
            return placements.filter(
                topic__type="section",
                topic__parent_id=topic_node.id,
            )
        return placements
