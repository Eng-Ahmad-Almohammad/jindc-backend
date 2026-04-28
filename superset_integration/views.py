"""Views for superset_integration app API endpoints."""

import logging
from typing import Any, Dict, List, Optional, Type

from django.db import models
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext_lazy as _
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView, ListCreateAPIView, RetrieveAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import Serializer
from rest_framework.views import APIView

from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from content.models import ContentNode
from identity.permissions import HasAccessContext, HasPermissionWithContext
from workflow.models import WorkflowExecutionStatusChoices
from workflow.services import (
    create_dashboard_version_for_update,
    create_dataset_version_for_update,
    submit_content_to_workflow,
)
from workflow.utils import (
    check_active_workflow_in_version_chain,
    get_latest_published_versions,
    get_workflow_instance_for_content,
)

from .filters import DashboardAdminFilter, DashboardPublicFilter, DatasetAdminFilter, DatasetPublicFilter
from .models import Dashboard, Dataset, DatasetConfiguration
from .serializers import (
    AvailableSectionsResponseSerializer,
    DashboardCreateUpdateSerializer,
    DashboardDetailSerializer,
    DashboardListSerializer,
    DashboardProviderConfigSerializer,
    DatasetConfigurationCreateSerializer,
    DatasetConfigurationDetailSerializer,
    DatasetCreateSerializer,
    DatasetDetailSerializer,
    DatasetListSerializer,
    EmbedTokenSerializer,
    SupersetDashboardSerializer,
    SupersetDatasetColumnsSerializer,
    SupersetDatasetSerializer,
)
from .superset_client import SupersetClientManager

logger = logging.getLogger(__name__)


class AvailableChartsView(APIView):
    """List charts available in Superset filtered by chart type and search term.

    Requires permission with EMPLOYEE context to access.
    """

    CHART_TYPE_CHOICES = {
        "big_number": "big_number_total",
        "big_number_with_trend": "big_number",
    }

    def get_permissions(self: "AvailableChartsView") -> list:
        """Return permission classes for this view."""
        return [
            HasAccessContext(required_context="EMPLOYEE"),
        ]

    def get(
        self: "AvailableChartsView",
        request: Request,
    ) -> Response:
        """Return charts available from Superset filtered by chart type and search.

        Query parameters:
        - chart_type: "big_number" (default) or "line"
        - search: Search term to filter charts by name (optional)
        - page: Page number (default: 1)
        - page_size: Number of results per page (default: 10)
        """
        # Validate and get query parameters
        self._validate_query_params(request)

        page = self._get_pagination_params(request)
        chart_type = self._get_chart_type(request)
        search_term = self._get_search_term(request)

        # Build filters
        filters = self._build_filters(chart_type, search_term)
        filters["columns"] = ["id", "slice_name", "viz_type"]
        # Fetch charts from Superset
        try:
            superset_response = SupersetClientManager.list_charts(
                filters=filters,
                page=page["page"],
                page_size=page["page_size"],
            )
            logger.info(
                "Available Superset charts retrieved",
                extra={
                    "event": "superset_integration.charts.available.retrieved",
                    "chart_type": chart_type,
                    "page": page["page"],
                    "page_size": page["page_size"],
                    "search_term": search_term,
                    "result_count": len(superset_response.get("result", [])),
                },
            )

            # Format and return response using REST framework pagination format
            return self._format_response(
                superset_response,
                chart_type,
                request,
            )
        except Exception as exc:  # pragma: no cover - relies on external service
            logger.exception(
                "Failed to fetch available Superset charts",
                extra={
                    "event": "superset_integration.charts.available.failed",
                    "chart_type": chart_type,
                    "search_term": search_term,
                },
            )
            return Response(
                {"error": f"Failed to fetch charts: {exc}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def _validate_query_params(
        self: "AvailableChartsView",
        request: Request,
    ) -> None:
        """Validate query parameters and raise ValidationError if invalid."""
        chart_type = request.query_params.get("chart_type", "big_number")
        if chart_type not in self.CHART_TYPE_CHOICES:
            valid_types = ", ".join(self.CHART_TYPE_CHOICES.keys())
            raise ValidationError(
                _("Invalid chart_type. Must be one of: %(valid_types)s")
                % {"valid_types": valid_types},
                code="invalid_chart_type",
            )

    def _get_pagination_params(
        self: "AvailableChartsView",
        request: Request,
    ) -> Dict[str, int]:
        """Extract and validate pagination parameters."""
        return {
            "page": self._get_non_negative_int(
                request.query_params.get("page"),
                default=1,
            ),
            "page_size": self._get_positive_int(
                request.query_params.get("page_size"),
                default=10,
            ),
        }

    def _get_chart_type(self: "AvailableChartsView", request: Request) -> str:
        """Extract chart_type parameter with default value."""
        return request.query_params.get("chart_type", "big_number")

    def _get_search_term(
        self: "AvailableChartsView",
        request: Request,
    ) -> Optional[str]:
        """Extract search term parameter if provided."""
        search = request.query_params.get("search", "").strip()
        return search if search else None

    def _build_filters(
        self: "AvailableChartsView",
        chart_type: str,
        search_term: Optional[str],
    ) -> Dict[str, List[Dict[str, str]]]:
        """Build Superset filter format from chart_type and search_term."""
        filters_list = []

        # Add chart type filter
        superset_viz_type = self.CHART_TYPE_CHOICES[chart_type]
        filters_list.append(
            {
                "col": "viz_type",
                "opr": "eq",
                "value": superset_viz_type,
            },
        )

        # Add search filter if provided
        if search_term:
            filters_list.append(
                {
                    "col": "slice_name",
                    "opr": "ct",
                    "value": search_term,
                },
            )

        return {"filters": filters_list}

    def _format_response(
        self: "AvailableChartsView",
        superset_response: Dict[str, Any],
        chart_type: str,
        request: Request,
    ) -> Response:
        """Format the response using REST framework pagination format."""
        charts = superset_response.get("result", [])
        total = superset_response.get("count", len(charts))

        # Get pagination parameters
        page_number = self._get_non_negative_int(
            request.query_params.get("page"),
            default=1,
        )
        page_size = self._get_positive_int(
            request.query_params.get("page_size"),
            default=10,
        )

        # Calculate pagination URLs
        base_url = request.build_absolute_uri(request.path)
        query_params = request.query_params.copy()

        # Build next URL
        next_url = None
        if page_number * page_size < total:
            query_params["page"] = page_number + 1
            next_url = f"{base_url}?{query_params.urlencode()}"

        # Build previous URL
        previous_url = None
        if page_number > 1:
            query_params["page"] = page_number - 1
            previous_url = f"{base_url}?{query_params.urlencode()}"

        # Format response in standard REST framework pagination format
        response_data = {
            "count": total,
            "next": next_url,
            "previous": previous_url,
            "results": charts,
            "chart_type": chart_type,
        }

        return Response(response_data, status=status.HTTP_200_OK)

    @staticmethod
    def _get_non_negative_int(value: Any, default: int) -> int:
        """Parse a non-negative integer from query params with fallback."""
        try:
            parsed = int(value)
            if parsed >= 0:
                return parsed
        except (TypeError, ValueError):
            pass
        return default

    @staticmethod
    def _get_positive_int(value: Any, default: int) -> int:
        """Parse a positive integer from query params with fallback."""
        try:
            parsed = int(value)
            if parsed > 0:
                return parsed
        except (TypeError, ValueError):
            pass
        return default


class AvailableDatasetsView(APIView):
    """List datasets available in Superset that are not yet published locally."""

    def get_permissions(self: "AvailableDatasetsView") -> list[BasePermission]:
        """Restrict available datasets endpoint to employee context."""
        return [
            HasAccessContext(required_context="EMPLOYEE"),
        ]

    def get(
        self: "AvailableDatasetsView",
        request: Request,
    ) -> Response:
        """Return datasets available for publication."""
        try:
            page = self._get_non_negative_int(
                request.query_params.get("page"),
                default=1,
            )
            page_size = self._get_positive_int(
                request.query_params.get("page_size"),
                default=10,
            )

            search_term = request.query_params.get("search")
            filters = self._build_dataset_filters(search_term)

            superset_response = SupersetClientManager.list_datasets(
                page=page,
                page_size=page_size,
                columns=["id", "table_name"],
                filters=filters,
            )

            superset_datasets = superset_response.get("result", [])
            total = superset_response.get("count", len(superset_datasets))
            available = [
                {
                    "id": dataset.get("id"),
                    "table_name": dataset.get("table_name") or "",
                }
                for dataset in superset_datasets
                if dataset.get("id") is not None
            ]

            serializer = SupersetDatasetSerializer(available, many=True)
            logger.info(
                "Available Superset datasets retrieved",
                extra={
                    "event": "superset_integration.datasets.available.retrieved",
                    "page": page,
                    "page_size": page_size,
                    "search_term": search_term,
                    "result_count": len(available),
                },
            )
            return Response(
                {
                    "page": page,
                    "page_size": page_size,
                    "total": total,
                    "results": serializer.data,
                },
            )
        except Exception as exc:  # pragma: no cover - relies on external service
            logger.exception(
                "Failed to fetch available Superset datasets",
                extra={
                    "event": "superset_integration.datasets.available.failed",
                },
            )
            return Response(
                {"error": f"Failed to fetch datasets: {exc}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @staticmethod
    def _build_dataset_filters(
        search_term: Optional[str],
    ) -> Optional[Dict[str, List[Dict[str, object]]]]:
        """Compose Superset filters for available dataset lookup."""
        filter_clauses: List[Dict[str, object]] = []
        if search_term:
            filter_clauses.append(
                {
                    "col": "table_name",
                    "opr": "ct",
                    "value": search_term,
                },
            )

        if not filter_clauses:
            return None

        return {"filters": filter_clauses}

    @staticmethod
    def _get_normalized_published_superset_ids() -> List[object]:
        """Return Superset dataset IDs stored locally, normalized for filtering."""
        normalized_ids: List[object] = []
        for superset_id in Dataset.objects.values_list(
            "superset_dataset_id",
            flat=True,
        ):
            if not superset_id:
                continue
            try:
                normalized_ids.append(int(superset_id))
            except (TypeError, ValueError):
                normalized_ids.append(str(superset_id))
        return normalized_ids

    @staticmethod
    def _get_non_negative_int(value: Any, default: int) -> int:
        """Parse a non-negative integer from query params with fallback."""
        try:
            parsed = int(value)
            if parsed >= 0:
                return parsed
        except (TypeError, ValueError):
            pass
        return default

    @staticmethod
    def _get_positive_int(value: Any, default: int) -> int:
        """Parse a positive integer from query params with fallback."""
        try:
            parsed = int(value)
            if parsed > 0:
                return parsed
        except (TypeError, ValueError):
            pass
        return default


class DatasetColumnsView(APIView):
    """Retrieve column names for a specific Superset dataset."""

    def get_permissions(self: "DatasetColumnsView") -> list[BasePermission]:
        """Restrict dataset columns endpoint to employee context."""
        return [
            HasAccessContext(required_context="EMPLOYEE"),
        ]

    def get(
        self: "DatasetColumnsView",
        request: Request,
        superset_id: int,
    ) -> Response:
        """Return column names for the given Superset dataset ID."""
        try:
            dataset_details = SupersetClientManager.get_dataset_by_id(superset_id)
        except Exception as exc:  # pragma: no cover - relies on external service
            logger.exception(
                "Failed to fetch Superset dataset columns",
                extra={
                    "event": "superset_integration.dataset.columns.failed",
                    "superset_id": superset_id,
                },
            )
            return Response(
                {"error": f"Failed to fetch dataset details: {exc}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        columns_meta = dataset_details.get("columns") or []
        column_names = [
            column.get("column_name")
            for column in columns_meta
            if isinstance(column, dict) and column.get("column_name")
        ]

        serializer = SupersetDatasetColumnsSerializer(
            {
                "superset_id": superset_id,
                "columns": column_names,
            },
        )
        logger.info(
            "Superset dataset columns retrieved",
            extra={
                "event": "superset_integration.dataset.columns.retrieved",
                "superset_id": superset_id,
                "columns_count": len(column_names),
            },
        )
        return Response(serializer.data)


class DatasetAdminListCreateView(ListCreateAPIView):
    """Admin list/create endpoint for datasets."""

    queryset = (
        Dataset.objects.select_related("node", "node__parent", "node__parent__parent")
        .prefetch_related("shared_with_users")
        .filter(is_archived=False)
        .order_by("-created_at")
    )
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = DatasetAdminFilter

    def get_permissions(self: "DatasetAdminListCreateView") -> list[BasePermission]:
        """Return permission classes based on method."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "superset_integration.dataset.read_dataset",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "superset_integration.dataset.write_dataset",
                access_context="EMPLOYEE",
            ),
        ]

    def get_serializer_class(self: "DatasetAdminListCreateView") -> Type[Serializer]:
        """Return serializer for list or create operations."""
        if self.request.method == "POST":
            return DatasetCreateSerializer
        return DatasetListSerializer

    def get_queryset(self: "DatasetAdminListCreateView") -> models.QuerySet[Dataset]:
        """Return datasets visible to current user.

        - Node-linked datasets are visible to users with read permission.
        - User-shared datasets are only visible to creator/shared users/superuser.
        """
        queryset = super().get_queryset()
        user = self.request.user
        if not user or not user.is_authenticated:
            return queryset.filter(node__isnull=False)
        if user.is_superuser:
            return queryset
        return queryset.filter(
            Q(node__isnull=False) | Q(created_by=user) | Q(shared_with_users=user),
        ).distinct()

    def create(
        self: "DatasetAdminListCreateView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Create a dataset draft."""
        serializer = self.get_serializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        dataset = serializer.save()
        logger.info(
            "Dataset created",
            extra={
                "event": "superset_integration.dataset.created",
                "dataset_id": str(dataset.id),
                "superset_dataset_id": dataset.superset_dataset_id,
            },
        )
        audit_log(
            actor=request.user,
            action="created",
            module=AuditModuleChoices.DATASET,
            request=request,
            content_object=dataset,
            data_after=build_audit_snapshot(dataset),
        )
        response_serializer = DatasetDetailSerializer(dataset)
        headers = self.get_success_headers(response_serializer.data)
        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED,
            headers=headers,
        )


class DatasetAdminRetrieveUpdateDestroyView(RetrieveUpdateDestroyAPIView):
    """Admin retrieve/update/delete endpoint for datasets."""

    queryset = Dataset.objects.select_related(
        "node",
        "node__parent",
        "node__parent__parent",
    ).prefetch_related("shared_with_users")
    lookup_field = "id"

    def get_permissions(
        self: "DatasetAdminRetrieveUpdateDestroyView",
    ) -> list[BasePermission]:
        """Return permission classes based on method."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "superset_integration.dataset.read_dataset",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "superset_integration.dataset.write_dataset",
                access_context="EMPLOYEE",
            ),
        ]

    def get_serializer_class(
        self: "DatasetAdminRetrieveUpdateDestroyView",
    ) -> Type[Serializer]:
        """Return serializer class based on request method."""
        if self.request.method in ["PUT", "PATCH"]:
            return DatasetCreateSerializer
        return DatasetDetailSerializer

    def get_queryset(
        self: "DatasetAdminRetrieveUpdateDestroyView",
    ) -> models.QuerySet[Dataset]:
        """Return detail queryset constrained by dataset visibility rules."""
        queryset = super().get_queryset()
        user = self.request.user
        if not user or not user.is_authenticated:
            return queryset.filter(node__isnull=False)
        if user.is_superuser:
            return queryset
        return queryset.filter(
            Q(node__isnull=False) | Q(created_by=user) | Q(shared_with_users=user),
        ).distinct()

    def update(
        self: "DatasetAdminRetrieveUpdateDestroyView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Update dataset with workflow lock guards and versioning."""
        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        workflow_instance = get_workflow_instance_for_content(Dataset, str(instance.id))
        if workflow_instance:
            if workflow_instance.status == WorkflowExecutionStatusChoices.COMPLETED:
                serializer = self.get_serializer(
                    instance,
                    data=request.data,
                    partial=partial,
                    context={"request": request},
                )
                serializer.is_valid(raise_exception=True)
                new_dataset = create_dataset_version_for_update(
                    instance=instance,
                    user=request.user,
                    validated_data=serializer.validated_data,
                    request=request,
                )
                logger.info(
                    "Dataset version created from published update",
                    extra={
                        "event": "superset_integration.dataset.version_created_for_update",
                        "source_dataset_id": str(instance.id),
                        "new_dataset_id": str(new_dataset.id),
                    },
                )
                detail_serializer = DatasetDetailSerializer(new_dataset)
                return Response(detail_serializer.data, status=status.HTTP_200_OK)

            if workflow_instance.status in [
                WorkflowExecutionStatusChoices.SUBMITTED,
                WorkflowExecutionStatusChoices.ACTIVE,
                WorkflowExecutionStatusChoices.PAUSED,
            ]:
                logger.warning(
                    "Dataset update blocked by active workflow",
                    extra={
                        "event": "superset_integration.dataset.update.blocked.workflow_locked",
                        "dataset_id": str(instance.id),
                        "workflow_status": workflow_instance.status,
                    },
                )
                raise ValidationError(
                    {
                        "detail": _(
                            "Cannot update Dataset while it is in workflow review. "
                            "Withdraw or cancel the workflow first.",
                        ),
                    },
                    code="workflow_locked",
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
            "Dataset updated",
            extra={
                "event": "superset_integration.dataset.updated",
                "dataset_id": str(updated_instance.id),
                "changed_fields_count": len(_da),
            },
        )
        audit_log(
            actor=request.user,
            action="updated",
            module=AuditModuleChoices.DATASET,
            request=request,
            content_object=updated_instance,
            data_before=_db,
            data_after=_da,
        )
        detail_serializer = DatasetDetailSerializer(updated_instance)
        return Response(detail_serializer.data, status=status.HTTP_200_OK)

    def destroy(
        self: "DatasetAdminRetrieveUpdateDestroyView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Delete dataset with workflow lock guard.

        Prevents deletion of published versions if any version in the chain
        is submitted, active, or paused.
        """
        instance = self.get_object()
        workflow_instance = get_workflow_instance_for_content(Dataset, str(instance.id))

        # Check if this specific instance is in active workflow
        if workflow_instance and workflow_instance.status in [
            WorkflowExecutionStatusChoices.SUBMITTED,
            WorkflowExecutionStatusChoices.ACTIVE,
            WorkflowExecutionStatusChoices.PAUSED,
        ]:
            logger.warning(
                "Dataset delete blocked by active workflow",
                extra={
                    "event": "superset_integration.dataset.delete.blocked.workflow_locked",
                    "dataset_id": str(instance.id),
                    "workflow_status": workflow_instance.status,
                },
            )
            raise ValidationError(
                {
                    "detail": _(
                        "Cannot delete Dataset while it is in workflow review. "
                        "Withdraw or cancel the workflow first.",
                    ),
                },
                code="workflow_locked",
            )

        # If this is a published version, check if any version in chain is under review
        if (
            workflow_instance
            and workflow_instance.status == WorkflowExecutionStatusChoices.COMPLETED
        ):
            blocking_instance = check_active_workflow_in_version_chain(instance)
            if blocking_instance:
                logger.warning(
                    "Dataset delete blocked by active newer version in workflow",
                    extra={
                        "event": "superset_integration.dataset.delete.blocked.active_version_in_chain",
                        "dataset_id": str(instance.id),
                    },
                )
                raise ValidationError(
                    {
                        "detail": _(
                            "Cannot delete published Dataset version while a newer version "
                            "is in workflow review. Cancel or withdraw the newer version's workflow first.",
                        ),
                    },
                    code="active_version_in_chain",
                )

        audit_log(
            actor=request.user,
            action="deleted",
            module=AuditModuleChoices.DATASET,
            request=request,
            content_object=instance,
            data_before=build_audit_snapshot(instance),
        )
        logger.info(
            "Dataset deleted",
            extra={
                "event": "superset_integration.dataset.deleted",
                "dataset_id": str(instance.id),
            },
        )
        return super().destroy(request, *args, **kwargs)


class DatasetSubmitToWorkflowView(APIView):
    """Submit dataset to workflow."""

    def get_permissions(self: "DatasetSubmitToWorkflowView") -> list[BasePermission]:
        """Require write permission and ownership."""
        return [
            HasPermissionWithContext(
                "superset_integration.dataset.write_dataset",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "DatasetSubmitToWorkflowView",
        request: Request,
        id: str,
    ) -> Response:
        """Submit (or resubmit) dataset to workflow."""
        dataset = get_object_or_404(Dataset, id=id)
        self.check_object_permissions(request, dataset)
        submit_content_to_workflow(dataset, request.user, request=request)
        logger.info(
            "Dataset submitted to workflow",
            extra={
                "event": "superset_integration.dataset.workflow_submitted",
                "dataset_id": str(dataset.id),
            },
        )
        audit_log(
            actor=request.user,
            action="submitted_to_workflow",
            module=AuditModuleChoices.DATASET,
            request=request,
            content_object=dataset,
            data_after=build_audit_snapshot(dataset),
        )
        return Response(
            {"detail": "Dataset submitted to workflow successfully."},
            status=status.HTTP_201_CREATED,
        )


class DatasetPublicListView(ListAPIView):
    """Public list endpoint for datasets (latest published versions only)."""

    serializer_class = DatasetListSerializer
    permission_classes = [AllowAny]
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = DatasetPublicFilter

    def get_queryset(self: "DatasetPublicListView") -> models.QuerySet[Dataset]:
        """Return latest published dataset versions only."""
        queryset = (
            Dataset.objects.select_related(
                "node",
                "node__parent",
                "node__parent__parent",
                "created_by",
            )
            .prefetch_related("shared_with_users")
            .filter(
                node__isnull=False,
            )
        )
        return get_latest_published_versions(Dataset, queryset).order_by("-created_at")


class DatasetPublicDetailView(RetrieveAPIView):
    """Public detail endpoint for datasets (latest published versions only)."""

    serializer_class = DatasetDetailSerializer
    permission_classes = [AllowAny]
    lookup_field = "id"

    def get_queryset(self: "DatasetPublicDetailView") -> models.QuerySet[Dataset]:
        """Return latest published dataset versions only."""
        queryset = (
            Dataset.objects.select_related(
                "node",
                "node__parent",
                "node__parent__parent",
            )
            .prefetch_related("shared_with_users")
            .filter(
                node__isnull=False,
            )
        )
        return get_latest_published_versions(Dataset, queryset)


class DatasetDataView(APIView):
    """Get actual data from a published dataset."""

    def get(self: "DatasetDataView", request: Request, dataset_id: str) -> Response:
        """Get data for a dataset with optional query context."""
        try:
            # Get latest published dataset by ULID
            dataset = get_object_or_404(
                get_latest_published_versions(
                    Dataset,
                    Dataset.objects.select_related(
                        "node",
                        "node__parent",
                        "node__parent__parent",
                    ),
                ),
                id=dataset_id,
            )

            # Convert superset_dataset_id (string) to int for Superset API
            try:
                superset_id = int(dataset.superset_dataset_id)
            except (ValueError, TypeError) as e:
                logger.warning(
                    "Dataset data fetch failed: invalid Superset dataset ID",
                    extra={
                        "event": "superset_integration.dataset.data.failed.invalid_superset_id",
                        "dataset_id": str(dataset.id),
                    },
                )
                return Response(
                    {"error": f"Invalid Superset dataset ID: {str(e)}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            limit = request.query_params.get("limit")
            offset = request.query_params.get("offset")
            if limit:
                limit = int(limit)
            if offset:
                offset = int(offset)
            query_context = {}
            # Build query context from selected columns
            column_names = dataset.get_column_names()
            if column_names:
                query_context = {
                    "datasource": {
                        "id": superset_id,
                        "type": "table",
                    },
                    "queries": [
                        {
                            "columns": column_names,
                            "metrics": [],
                            "orderby": [],
                            "filters": [],
                            "is_rowcount": False,
                            "result_type": "results",
                        },
                    ],
                    "result_format": "json",
                    "result_type": "results",
                }
            if limit is not None and offset is not None and query_context:
                query_context["queries"][0]["row_limit"] = limit
                query_context["queries"][0]["row_offset"] = offset

            # Get dataset data from Superset
            data = SupersetClientManager.get_dataset_data(
                superset_id,
                query_context,
            )

            # Extract the data from Superset response
            superset_data = data.get("result", [{}])[0].get("data", {})

            # Map column names to labels
            column_mapping = dataset.get_column_mapping()
            if column_mapping and superset_data:
                mapped_data = self._map_column_names_to_labels(
                    superset_data,
                    column_mapping,
                )
            else:
                mapped_data = superset_data

            result_size = len(mapped_data) if isinstance(mapped_data, list) else 1
            logger.info(
                "Dataset data retrieved",
                extra={
                    "event": "superset_integration.dataset.data.retrieved",
                    "dataset_id": str(dataset.id),
                    "superset_dataset_id": dataset.superset_dataset_id,
                    "limit": limit,
                    "offset": offset,
                    "result_size": result_size,
                },
            )
            return Response(mapped_data)

        except Exception as exc:
            logger.exception(
                "Failed to fetch dataset data",
                extra={
                    "event": "superset_integration.dataset.data.failed",
                    "dataset_id": str(dataset_id),
                },
            )
            return Response(
                {"error": f"Failed to fetch dataset data: {str(exc)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @staticmethod
    def _map_column_names_to_labels(
        data: Dict[str, Any],
        column_mapping: Dict[str, str],
    ) -> Dict[str, Any] | List[Dict[str, Any]]:
        """Map Superset column names to admin-defined labels.

        Handles both columnar format (dict with lists) and row format (list of dicts).

        Args:
            data: Superset data in either format:
                - Columnar: {"col1": [val1, val2, ...], "col2": [val1, val2, ...]}
                - Row: [{"col1": val1, "col2": val2}, {"col1": val1, "col2": val2}]
            column_mapping: Dictionary mapping column name -> label.

        Returns:
            Data with column names replaced by labels.
        """
        if not data or not column_mapping:
            return data

        # Check if it's columnar format (dict with lists/arrays)
        if isinstance(data, dict):
            if not data:
                return data
            # Check if values are lists (columnar format)
            first_value = next(iter(data.values()))
            if isinstance(first_value, list):
                # Columnar format: just rename the keys (most efficient for large datasets)
                return {
                    column_mapping.get(key, key): value for key, value in data.items()
                }
            # If it's a dict but not columnar, treat as single row
            return {column_mapping.get(key, key): value for key, value in data.items()}

        # Row format: list of dictionaries
        if isinstance(data, list):
            return [
                {column_mapping.get(key, key): value for key, value in row.items()}
                for row in data
            ]

        return data


class DashboardAdminListCreateView(ListCreateAPIView):
    """Admin list/create endpoint for dashboards."""

    queryset = (
        Dashboard.objects.select_related("content_type", "created_by")
        .prefetch_related("shared_with_users")
        .filter(
            is_archived=False,
        )
        .order_by("-created_at")
    )
    serializer_class = DashboardListSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = DashboardAdminFilter
    pagination_class = LimitOffsetPagination

    def get_permissions(self: "DashboardAdminListCreateView") -> list[BasePermission]:
        """Return permission classes based on method."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "superset_integration.dashboard.read_dashboard",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "superset_integration.dashboard.write_dashboard",
                access_context="EMPLOYEE",
            ),
        ]

    def get_serializer_class(self: "DashboardAdminListCreateView") -> Type[Serializer]:
        """Return appropriate serializer based on HTTP method."""
        if self.request.method == "POST":
            return DashboardCreateUpdateSerializer
        return DashboardListSerializer

    def get_queryset(
        self: "DashboardAdminListCreateView",
    ) -> models.QuerySet[Dashboard]:
        """Return dashboards visible to current user.

        - Open dashboards (no shared users) are visible to users with read permission.
        - Shared dashboards are visible only to creator/shared users/superuser.
        """
        queryset = super().get_queryset()
        user = self.request.user
        if not user or not user.is_authenticated:
            return queryset.filter(shared_with_users__isnull=True)
        if user.is_superuser:
            return queryset
        return queryset.filter(
            Q(shared_with_users__isnull=True)
            | Q(created_by=user)
            | Q(shared_with_users=user),
        ).distinct()

    def create(
        self: "DashboardAdminListCreateView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Create a new dashboard draft with provider configs."""
        serializer = self.get_serializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        try:
            dashboard = serializer.save()
            logger.info(
                "Dashboard created",
                extra={
                    "event": "superset_integration.dashboard.created",
                    "dashboard_id": str(dashboard.id),
                },
            )
        except ValidationError:
            raise
        except Exception as exc:
            logger.exception(
                "Failed to create dashboard",
                extra={
                    "event": "superset_integration.dashboard.create.failed",
                },
            )
            return Response(
                {"error": _(f"Failed to create dashboard: {str(exc)}")},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        audit_log(
            actor=request.user,
            action="created",
            module=AuditModuleChoices.DASHBOARD,
            request=request,
            content_object=dashboard,
            data_after=build_audit_snapshot(dashboard),
        )
        detail_serializer = DashboardDetailSerializer(dashboard)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)


class DashboardPublicListView(ListAPIView):
    """Public list endpoint for dashboards (latest published versions only)."""

    serializer_class = DashboardListSerializer
    permission_classes = [AllowAny]
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = DashboardPublicFilter

    def get_queryset(self: "DashboardPublicListView") -> models.QuerySet[Dashboard]:
        """Return latest published dashboards that have at least one active provider config."""
        queryset = (
            Dashboard.objects.select_related("content_type", "created_by")
            .prefetch_related("shared_with_users", "provider_configs")
            .filter(
                shared_with_users__isnull=True,
                provider_configs__is_active=True,
            )
            .distinct()
        )
        return get_latest_published_versions(Dashboard, queryset).order_by(
            "-created_at",
        )


class AvailableSectionsView(APIView):
    """View for getting sections for dashboard placement.

    Returns all published sections (optionally filtered by search), each marked as available.
    """

    def get_permissions(self: "AvailableSectionsView") -> list:
        """Return permission classes for this view."""
        return [
            HasAccessContext(required_context="EMPLOYEE"),
        ]

    def get(self: "AvailableSectionsView", request: Request) -> Response:
        """Get all sections that can be used for dashboard placement.

        Query parameters:
        - search: Search term to filter sections by name_en or name_ar (optional)

        Returns a list of sections that don't have a dashboard yet.
        Each section includes id, name_en, name_ar, description_en, description_ar, and available flag.
        """
        search_term = self._get_search_term(request)

        # Get published sections only
        sections_queryset = get_latest_published_versions(
            ContentNode,
            ContentNode.objects.filter(type="section").select_related(
                "section_meta",
            ),
        )

        # Apply search filter if provided
        if search_term:
            sections_queryset = sections_queryset.filter(
                Q(name_en__icontains=search_term) | Q(name_ar__icontains=search_term),
            )

        # Build list of available sections (all published sections are allowed now)
        result = {"sections": []}
        for section in sections_queryset:
            section_id_str = str(section.id)
            result["sections"].append(
                {
                    "id": section_id_str,
                    "name_en": section.name_en,
                    "name_ar": section.name_ar,
                    "description_en": section.description_en or None,
                    "description_ar": section.description_ar or None,
                    "available": True,
                },
            )

        # Serialize and return
        response_serializer = AvailableSectionsResponseSerializer(data=result)
        response_serializer.is_valid(raise_exception=True)

        return Response(
            response_serializer.validated_data,
            status=status.HTTP_200_OK,
        )

    def _get_search_term(
        self: "AvailableSectionsView",
        request: Request,
    ) -> Optional[str]:
        """Extract search term parameter."""
        search = request.query_params.get("search", "").strip()
        return search if search else None


class DashboardAdminRetrieveUpdateDestroyView(RetrieveUpdateDestroyAPIView):
    """Admin retrieve/update/delete endpoint for dashboards."""

    queryset = (
        Dashboard.objects.all()
        .select_related("content_type", "created_by")
        .prefetch_related("shared_with_users")
    )
    serializer_class = DashboardDetailSerializer
    lookup_field = "id"

    def get_permissions(
        self: "DashboardAdminRetrieveUpdateDestroyView",
    ) -> list[BasePermission]:
        """Return permission classes based on request method."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "superset_integration.dashboard.read_dashboard",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "superset_integration.dashboard.write_dashboard",
                access_context="EMPLOYEE",
            ),
        ]

    def get_serializer_class(
        self: "DashboardAdminRetrieveUpdateDestroyView",
    ) -> Type[Serializer]:
        """Return appropriate serializer based on HTTP method."""
        if self.request.method in ["PUT", "PATCH"]:
            return DashboardCreateUpdateSerializer
        return DashboardDetailSerializer

    def get_queryset(
        self: "DashboardAdminRetrieveUpdateDestroyView",
    ) -> models.QuerySet[Dashboard]:
        """Return detail queryset constrained by dashboard visibility rules."""
        queryset = super().get_queryset()
        user = self.request.user
        if not user or not user.is_authenticated:
            return queryset.filter(shared_with_users__isnull=True)
        if user.is_superuser:
            return queryset
        return queryset.filter(
            Q(shared_with_users__isnull=True)
            | Q(created_by=user)
            | Q(shared_with_users=user),
        ).distinct()

    def update(
        self: "DashboardAdminRetrieveUpdateDestroyView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Update dashboard with workflow lock guards and versioning."""
        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        workflow_instance = get_workflow_instance_for_content(
            Dashboard,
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
                new_dashboard = create_dashboard_version_for_update(
                    instance=instance,
                    user=request.user,
                    validated_data=serializer.validated_data,
                    request=request,
                )
                logger.info(
                    "Dashboard version created from published update",
                    extra={
                        "event": "superset_integration.dashboard.version_created_for_update",
                        "source_dashboard_id": str(instance.id),
                        "new_dashboard_id": str(new_dashboard.id),
                    },
                )
                detail_serializer = DashboardDetailSerializer(new_dashboard)
                return Response(detail_serializer.data, status=status.HTTP_200_OK)

            if workflow_instance.status in [
                WorkflowExecutionStatusChoices.SUBMITTED,
                WorkflowExecutionStatusChoices.ACTIVE,
                WorkflowExecutionStatusChoices.PAUSED,
            ]:
                logger.warning(
                    "Dashboard update blocked by active workflow",
                    extra={
                        "event": "superset_integration.dashboard.update.blocked.workflow_locked",
                        "dashboard_id": str(instance.id),
                        "workflow_status": workflow_instance.status,
                    },
                )
                raise ValidationError(
                    {
                        "detail": _(
                            "Cannot update Dashboard while it is in workflow review. "
                            "Withdraw or cancel the workflow first.",
                        ),
                    },
                    code="workflow_locked",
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
            "Dashboard updated",
            extra={
                "event": "superset_integration.dashboard.updated",
                "dashboard_id": str(updated_instance.id),
                "changed_fields_count": len(_da),
            },
        )
        audit_log(
            actor=request.user,
            action="updated",
            module=AuditModuleChoices.DASHBOARD,
            request=request,
            content_object=updated_instance,
            data_before=_db,
            data_after=_da,
        )
        detail_serializer = DashboardDetailSerializer(updated_instance)
        return Response(detail_serializer.data)

    def destroy(
        self: "DashboardAdminRetrieveUpdateDestroyView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Delete dashboard with workflow lock guard.

        Prevents deletion of published versions if any version in the chain
        is submitted, active, or paused.
        """
        instance = self.get_object()
        workflow_instance = get_workflow_instance_for_content(
            Dashboard,
            str(instance.id),
        )

        # Check if this specific instance is in active workflow
        if workflow_instance and workflow_instance.status in [
            WorkflowExecutionStatusChoices.SUBMITTED,
            WorkflowExecutionStatusChoices.ACTIVE,
            WorkflowExecutionStatusChoices.PAUSED,
        ]:
            logger.warning(
                "Dashboard delete blocked by active workflow",
                extra={
                    "event": "superset_integration.dashboard.delete.blocked.workflow_locked",
                    "dashboard_id": str(instance.id),
                    "workflow_status": workflow_instance.status,
                },
            )
            raise ValidationError(
                {
                    "detail": _(
                        "Cannot delete Dashboard while it is in workflow review. "
                        "Withdraw or cancel the workflow first.",
                    ),
                },
                code="workflow_locked",
            )

        # If this is a published version, check if any version in chain is under review
        if (
            workflow_instance
            and workflow_instance.status == WorkflowExecutionStatusChoices.COMPLETED
        ):
            blocking_instance = check_active_workflow_in_version_chain(instance)
            if blocking_instance:
                logger.warning(
                    "Dashboard delete blocked by active newer version in workflow",
                    extra={
                        "event": "superset_integration.dashboard.delete.blocked.active_version_in_chain",
                        "dashboard_id": str(instance.id),
                    },
                )
                raise ValidationError(
                    {
                        "detail": _(
                            "Cannot delete published Dashboard version while a newer version "
                            "is in workflow review. Cancel or withdraw the newer version's workflow first.",
                        ),
                    },
                    code="active_version_in_chain",
                )

        audit_log(
            actor=request.user,
            action="deleted",
            module=AuditModuleChoices.DASHBOARD,
            request=request,
            content_object=instance,
            data_before=build_audit_snapshot(instance),
        )
        logger.info(
            "Dashboard deleted",
            extra={
                "event": "superset_integration.dashboard.deleted",
                "dashboard_id": str(instance.id),
            },
        )
        return super().destroy(request, *args, **kwargs)


class DashboardSubmitToWorkflowView(APIView):
    """Submit dashboard to workflow."""

    def get_permissions(self: "DashboardSubmitToWorkflowView") -> list[BasePermission]:
        """Require write permission and ownership."""
        return [
            HasPermissionWithContext(
                "superset_integration.dashboard.write_dashboard",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "DashboardSubmitToWorkflowView",
        request: Request,
        id: str,
    ) -> Response:
        """Submit (or resubmit) dashboard to workflow."""
        dashboard = get_object_or_404(Dashboard, id=id)
        self.check_object_permissions(request, dashboard)
        submit_content_to_workflow(dashboard, request.user, request=request)
        logger.info(
            "Dashboard submitted to workflow",
            extra={
                "event": "superset_integration.dashboard.workflow_submitted",
                "dashboard_id": str(dashboard.id),
            },
        )
        audit_log(
            actor=request.user,
            action="submitted_to_workflow",
            module=AuditModuleChoices.DASHBOARD,
            request=request,
            content_object=dashboard,
            data_after=build_audit_snapshot(dashboard),
        )
        return Response(
            {"detail": "Dashboard submitted to workflow successfully."},
            status=status.HTTP_201_CREATED,
        )


class DashboardPublicDetailView(RetrieveAPIView):
    """Public detail endpoint for dashboards (latest published versions only)."""

    serializer_class = DashboardDetailSerializer
    permission_classes = [AllowAny]
    lookup_field = "id"

    def get_queryset(self: "DashboardPublicDetailView") -> models.QuerySet[Dashboard]:
        """Return latest published dashboards that have at least one active provider config."""
        queryset = (
            Dashboard.objects.select_related("content_type", "created_by")
            .prefetch_related("shared_with_users", "provider_configs")
            .filter(
                shared_with_users__isnull=True,
                provider_configs__is_active=True,
            )
            .distinct()
        )
        return get_latest_published_versions(Dashboard, queryset)


# ============================================================
# =============== Dashboard Views (from dashboards) =========
# ============================================================


class AvailableDashboardsView(APIView):
    """List dashboards available from Superset (not yet published)."""

    def get_permissions(self: "AvailableDashboardsView") -> list[BasePermission]:
        """Restrict available dashboards endpoint to employee context."""
        return [
            HasAccessContext(required_context="EMPLOYEE"),
        ]

    def get(self: "AvailableDashboardsView", request: Request) -> Response:
        """Get list of available published dashboards from Superset."""
        try:
            limit = self._get_positive_int(
                request.query_params.get("limit"),
                default=100,
            )
            offset = self._get_non_negative_int(
                request.query_params.get("offset"),
                default=0,
            )
            page = offset // limit
            # Filter for published dashboards using Superset API
            filters = {
                "filters": [
                    {
                        "col": "published",
                        "opr": "eq",
                        "value": True,
                    },
                ],
                "page": page,
                "page_size": limit,
            }
            dashboards = SupersetClientManager.list_dashboards(filters)
            logger.info(
                "Available Superset dashboards retrieved",
                extra={
                    "event": "superset_integration.dashboards.available.retrieved",
                    "limit": limit,
                    "offset": offset,
                    "result_count": len(dashboards),
                },
            )
            serializer = SupersetDashboardSerializer(dashboards, many=True)
            return Response(serializer.data)
        except Exception as exc:
            logger.exception(
                "Failed to fetch available Superset dashboards",
                extra={
                    "event": "superset_integration.dashboards.available.failed",
                },
            )
            return Response(
                {"error": f"Failed to fetch dashboards: {str(exc)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @staticmethod
    def _get_non_negative_int(value: Any, default: int) -> int:
        """Parse a non-negative integer from query params with fallback."""
        try:
            parsed = int(value)
            if parsed >= 0:
                return parsed
        except (TypeError, ValueError):
            pass
        return default

    @staticmethod
    def _get_positive_int(value: Any, default: int) -> int:
        """Parse a positive integer from query params with fallback."""
        try:
            parsed = int(value)
            if parsed > 0:
                return parsed
        except (TypeError, ValueError):
            pass
        return default


class EmbedTokenView(APIView):
    """Generate a Superset guest token for a published Superset-backed dashboard."""

    @staticmethod
    def _resolve_language(request: Request) -> str:
        """Resolve language from query param first, then Accept-Language header.

        Priority:
        1) `?language=...` query parameter from frontend (e.g. `ar`, `en`, `ar-SA`)
        2) `Accept-Language` request header
        3) default to `en`
        """
        param_language = (request.query_params.get("language") or "").strip().lower()
        if param_language:
            primary_param = param_language.split(",")[0].split("-")[0].strip()
            if primary_param.startswith("ar"):
                return "ar"
            if primary_param.startswith("en"):
                return "en"

        accept_language = request.headers.get(
            "Accept-Language",
        ) or request.META.get("HTTP_ACCEPT_LANGUAGE", "")
        primary_lang = (
            accept_language.split(",")[0].strip().lower() if accept_language else ""
        )
        return "ar" if primary_lang.startswith("ar") else "en"

    def get(self: "EmbedTokenView", request: Request, dashboard_id: str) -> Response:
        """Get a Superset guest token for the given dashboard."""
        try:
            dashboard = get_object_or_404(
                Dashboard.objects.prefetch_related("provider_configs").filter(
                    shared_with_users__isnull=True,
                ),
                id=dashboard_id,
            )

            lang = self._resolve_language(request)

            # Prefer the language-specific Superset config; fall back to the other language.
            config = (
                dashboard.provider_configs.filter(
                    provider="superset",
                    language=lang,
                    is_active=True,
                ).first()
                or dashboard.provider_configs.filter(
                    provider="superset",
                    is_active=True,
                ).first()
            )

            if not config or not config.embed_payload.get("embed_uuid"):
                return Response(
                    {
                        "error": (
                            "Dashboard does not have a Superset embed UUID. "
                            "Please configure Superset embedding first."
                        ),
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            embed_uuid = config.embed_payload["embed_uuid"]

            if request.user.is_authenticated:
                user_info = {
                    "username": request.user.username,
                    "user_id": str(request.user.id),
                }
            else:
                user_info = {"username": "guest", "user_id": "guest"}

            token_data = SupersetClientManager.generate_guest_token(
                embed_uuid,
                user_info,
            )
            response_serializer = EmbedTokenSerializer(token_data)
            logger.info(
                "Superset embed token generated",
                extra={
                    "event": "superset_integration.embed_token.generated",
                    "dashboard_id": str(dashboard.id),
                    "language": lang,
                    "authenticated": request.user.is_authenticated,
                },
            )
            return Response(response_serializer.data)

        except Exception as exc:
            logger.exception(
                "Failed to generate Superset embed token",
                extra={
                    "event": "superset_integration.embed_token.failed",
                    "dashboard_id": str(dashboard_id),
                },
            )
            return Response(
                {"error": f"Failed to generate embed token: {str(exc)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class DashboardEmbedView(APIView):
    """Return the active provider configs for a published dashboard.

    Clients use this endpoint to obtain the embed instructions for any BI provider
    (Flourish HTML snippet, Superset embed UUID, etc.) without needing a separate
    token call.
    """

    permission_classes = [AllowAny]

    def get(
        self: "DashboardEmbedView",
        request: Request,
        dashboard_id: str,
    ) -> Response:
        """Return provider configs for the given dashboard."""
        dashboard = get_object_or_404(
            Dashboard.objects.prefetch_related("provider_configs").filter(
                shared_with_users__isnull=True,
            ),
            id=dashboard_id,
        )
        configs = dashboard.provider_configs.filter(is_active=True).order_by(
            "provider",
            "language",
        )
        serializer = DashboardProviderConfigSerializer(configs, many=True)
        logger.info(
            "Dashboard embed providers retrieved",
            extra={
                "event": "superset_integration.dashboard_embed.providers.retrieved",
                "dashboard_id": str(dashboard.id),
                "providers_count": len(serializer.data),
            },
        )
        return Response({"providers": serializer.data})


# ============================================================
# =============== Dataset Configuration Views ===============
# ============================================================


class DatasetConfigurationCreateView(APIView):
    """Create a dataset configuration."""

    def post(self: "DatasetConfigurationCreateView", request: Request) -> Response:
        """Create a new dataset configuration."""
        serializer = DatasetConfigurationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Create the configuration
        config = serializer.save()
        logger.info(
            "Dataset configuration created",
            extra={
                "event": "superset_integration.dataset_configuration.created",
                "dataset_configuration_id": str(config.id),
                "dataset_id": str(config.dataset_id),
            },
        )
        audit_log(
            actor=request.user,
            action="created",
            module=AuditModuleChoices.DATASET_CONFIGURATION,
            request=request,
            content_object=config,
            data_after=build_audit_snapshot(config),
        )

        # Return response with URL
        response_serializer = DatasetConfigurationDetailSerializer(config)
        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED,
        )


class DatasetConfigurationRetrieveView(APIView):
    """Get actual data from a dataset using its configuration."""

    def get(
        self: "DatasetConfigurationRetrieveView",
        request: Request,
        config_id: str,
    ) -> Response:
        """Get data for a dataset using configuration columns."""
        try:
            # Get the configuration
            config = get_object_or_404(DatasetConfiguration, id=config_id)
            limit = min(int(request.query_params.get("limit", 1000)), 1000)
            offset = request.query_params.get("offset", 0)

            # Get the associated dataset
            dataset = config.dataset

            # Validate that dataset is published
            if not dataset.is_published:
                logger.warning(
                    "Dataset configuration data fetch blocked: dataset not published",
                    extra={
                        "event": "superset_integration.dataset_configuration.data.blocked.dataset_unpublished",
                        "dataset_configuration_id": str(config.id),
                        "dataset_id": str(dataset.id),
                    },
                )
                return Response(
                    {"error": "Dataset is not published."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Convert superset_dataset_id (string) to int for Superset API
            try:
                superset_id = int(dataset.superset_dataset_id)
            except (ValueError, TypeError) as e:
                logger.warning(
                    "Dataset configuration data fetch failed: invalid Superset dataset ID",
                    extra={
                        "event": "superset_integration.dataset_configuration.data.failed.invalid_superset_id",
                        "dataset_configuration_id": str(config.id),
                        "dataset_id": str(dataset.id),
                    },
                )
                return Response(
                    {"error": f"Invalid Superset dataset ID: {str(e)}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Get optional query context from request body
            query_context = None

            # If no query context provided, build one from configuration columns
            if config.columns:
                query_context = {
                    "datasource": {
                        "id": superset_id,
                        "type": "table",
                    },
                    "queries": [
                        {
                            "columns": config.columns,
                            "metrics": [],
                            "orderby": [],
                            "filters": [],
                            "is_rowcount": False,
                            "row_limit": limit,
                            "row_offset": offset,
                            "result_type": "results",
                        },
                    ],
                    "result_format": "json",
                    "result_type": "full",
                }

            # Get dataset data from Superset
            data = SupersetClientManager.get_dataset_data(
                superset_id,
                query_context,
            )
            count = data.get("result", [{}])[0].get("rowcount", {})
            # Extract the data from Superset response
            superset_data = data.get("result", [{}])[0].get("data", {})

            # Map column names to labels (only for columns in the configuration)
            column_mapping = dataset.get_column_mapping()
            if column_mapping and superset_data:
                # Filter mapping to only include columns in this configuration
                config_column_mapping = {
                    name: label
                    for name, label in column_mapping.items()
                    if name in config.columns
                }
                mapped_data = DatasetDataView._map_column_names_to_labels(
                    superset_data,
                    config_column_mapping,
                )
            else:
                mapped_data = superset_data
            response_data = {
                "count": count,
                "data": mapped_data,
            }

            result_size = len(mapped_data) if isinstance(mapped_data, list) else 1
            logger.info(
                "Dataset configuration data retrieved",
                extra={
                    "event": "superset_integration.dataset_configuration.data.retrieved",
                    "dataset_configuration_id": str(config.id),
                    "dataset_id": str(dataset.id),
                    "limit": limit,
                    "offset": offset,
                    "result_size": result_size,
                },
            )
            return Response(response_data)

        except Exception as e:
            logger.exception(
                "Failed to fetch dataset configuration data",
                extra={
                    "event": "superset_integration.dataset_configuration.data.failed",
                    "dataset_configuration_id": str(config_id),
                },
            )
            return Response(
                {"error": f"Failed to fetch dataset data: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
