"""Views for superset_integration app API endpoints."""

import logging
from typing import Any, Dict, List, Optional, Type

from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListCreateAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import Serializer
from rest_framework.views import APIView

from content.models import ContentNode
from identity.permissions import HasPermissionWithContext

from .filters import DashboardFilter, DatasetFilter
from .models import Dashboard, Dataset, DatasetConfiguration
from .serializers import (
    AvailableSectionsResponseSerializer,
    DashboardCreateUpdateSerializer,
    DashboardDetailSerializer,
    DashboardListSerializer,
    DatasetConfigurationCreateSerializer,
    DatasetConfigurationDetailSerializer,
    DatasetCreateSerializer,
    DatasetDetailSerializer,
    DatasetListSerializer,
    EmbedTokenSerializer,
    PublishDatasetSerializer,
    PublishedDashboardSerializer,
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
            HasPermissionWithContext(
                "superset_integration.chart.list_superset_charts",
                access_context="EMPLOYEE",
            ),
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

            # Format and return response using REST framework pagination format
            return self._format_response(
                superset_response,
                chart_type,
                request,
            )
        except Exception as exc:  # pragma: no cover - relies on external service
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
                f"Invalid chart_type. Must be one of: {valid_types}",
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
            return Response(
                {
                    "page": page,
                    "page_size": page_size,
                    "total": total,
                    "results": serializer.data,
                },
            )
        except Exception as exc:  # pragma: no cover - relies on external service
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

        normalized_published_ids = (
            AvailableDatasetsView._get_normalized_published_superset_ids()
        )

        if normalized_published_ids:
            filter_clauses.append(
                {
                    "col": "id",
                    "opr": "neq",
                    "value": normalized_published_ids,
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

    def get(
        self: "DatasetColumnsView",
        request: Request,
        superset_id: int,
    ) -> Response:
        """Return column names for the given Superset dataset ID."""
        try:
            dataset_details = SupersetClientManager.get_dataset_by_id(superset_id)
        except Exception as exc:  # pragma: no cover - relies on external service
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
        return Response(serializer.data)


class DatasetViewSet(viewsets.ModelViewSet):
    """ViewSet for managing datasets."""

    queryset = (
        Dataset.objects.all()
        .select_related("node", "node__parent", "node__parent__parent")
        .order_by("-created_at")
    )
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = DatasetFilter

    def get_serializer_class(self: "DatasetViewSet") -> Type[Serializer]:
        """Return appropriate serializer based on action."""
        if self.action == "list":
            return DatasetListSerializer
        elif self.action in ["create"]:
            return DatasetCreateSerializer
        return DatasetDetailSerializer

    def create(
        self: "DatasetViewSet",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Publish a Superset dataset into the local system (moved from PublishDatasetView)."""
        publish_serializer = PublishDatasetSerializer(data=request.data)
        publish_serializer.is_valid(raise_exception=True)

        superset_id = publish_serializer.validated_data["superset_id"]
        node = publish_serializer.validated_data["node"]
        name_en = publish_serializer.validated_data.get("name_en")
        name_ar = publish_serializer.validated_data.get("name_ar")
        selected_columns = publish_serializer.validated_data["selected_columns"]

        try:
            dataset_details = (
                publish_serializer.dataset_details
                or SupersetClientManager.get_dataset_by_id(superset_id)
            )
        except Exception as exc:  # pragma: no cover - relies on external service
            return Response(
                {"error": f"Failed to fetch dataset details: {exc}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        table_name = dataset_details.get("table_name")
        name_en = name_en or table_name or f"Dataset {superset_id}"
        name_ar = name_ar or name_en

        dataset = Dataset.objects.create(
            node=node,
            superset_dataset_id=str(superset_id),
            name_en=name_en,
            name_ar=name_ar,
            selected_columns=selected_columns,
        )

        response_serializer = DatasetDetailSerializer(dataset)
        headers = self.get_success_headers(response_serializer.data)
        return Response(
            response_serializer.data,
            status=status.HTTP_201_CREATED,
            headers=headers,
        )

    @action(detail=False, methods=["get"], url_path="by-folder/(?P<folder_id>[^/.]+)")
    def by_folder(
        self: "DatasetViewSet",
        request: Request,
        folder_id: str | None = None,
    ) -> Response:
        """Get datasets linked to a specific folder."""
        datasets = self.queryset.filter(node_id=folder_id, node__type="folder")
        serializer = self.get_serializer(datasets, many=True)
        return Response(serializer.data)


class DatasetDataView(APIView):
    """Get actual data from a published dataset."""

    def get(self: "DatasetDataView", request: Request, dataset_id: str) -> Response:
        """Get data for a dataset with optional query context."""
        try:
            # Get the dataset by ULID
            dataset = get_object_or_404(
                Dataset,
                id=dataset_id,
                is_published=True,
            )

            # Convert superset_dataset_id (string) to int for Superset API
            try:
                superset_id = int(dataset.superset_dataset_id)
            except (ValueError, TypeError) as e:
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

            return Response(mapped_data)

        except Exception as e:
            return Response(
                {"error": f"Failed to fetch dataset data: {str(e)}"},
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


class DashboardListCreateView(ListCreateAPIView):
    """List and create Dashboards with place-based filtering."""

    queryset = (
        Dashboard.objects.all().select_related("content_type").order_by("-created_at")
    )
    serializer_class = DashboardListSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = DashboardFilter

    def get_queryset(self: "DashboardListCreateView") -> models.QuerySet[Dashboard]:
        """Return queryset for dashboards."""
        return super().get_queryset()

    def get(
        self: "DashboardListCreateView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """List Dashboards with optional section_id filter."""
        # Call parent get method (ListAPIView.get)
        return super().get(request, *args, **kwargs)

    def get_serializer_class(self: "DashboardListCreateView") -> Type[Serializer]:
        """Return appropriate serializer based on HTTP method."""
        if self.request.method == "POST":
            return DashboardCreateUpdateSerializer
        return DashboardListSerializer

    def create(
        self: "DashboardListCreateView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Create a new Dashboard."""
        serializer = self.get_serializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        # After validation, enable embedding in Superset and get embed UUID
        # This logic is duplicated from dashboards/views.py PublishDashboardView
        try:
            validated_data = serializer.validated_data
            superset_dashboard_id = validated_data.get("superset_dashboard_id")

            if superset_dashboard_id:
                # Convert string to int for Superset API
                try:
                    superset_id = int(superset_dashboard_id)
                except (ValueError, TypeError):
                    raise ValidationError(
                        {"superset_dashboard_id": "Invalid Superset dashboard ID"},
                        code="invalid",
                    )

                # Get dashboard details from Superset to ensure it exists
                dashboard_data = SupersetClientManager.get_dashboard_by_id(superset_id)

                # Check if already published (by superset_dashboard_id)
                if Dashboard.objects.filter(
                    superset_dashboard_id=superset_dashboard_id,
                ).exists():
                    raise ValidationError(
                        {"superset_dashboard_id": "Dashboard already published"},
                        code="invalid",
                    )

                # Enable embedding in Superset and get embed UUID
                embed_uuid = SupersetClientManager.enable_dashboard_embedding(
                    superset_id,
                )

                # Prepare additional fields to save with the dashboard
                additional_fields = {
                    "embed_uuid": embed_uuid,
                    "is_published": False,
                }

                # Set name_en and name_ar from Superset if not provided
                if not validated_data.get("name_en"):
                    additional_fields["name_en"] = dashboard_data.get(
                        "dashboard_title",
                        "Untitled Dashboard",
                    )
                if not validated_data.get("name_ar"):
                    additional_fields["name_ar"] = additional_fields.get(
                        "name_en",
                        validated_data.get("name_en", "Untitled Dashboard"),
                    )

                # Save the dashboard with embed_uuid and other fields
                dashboard = serializer.save(**additional_fields)
            else:
                # No superset_dashboard_id provided, save without embedding
                dashboard = serializer.save()
        except Exception as e:
            return Response(
                {"error": f"Failed to publish dashboard: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        # Use detail serializer for response
        detail_serializer = DashboardDetailSerializer(dashboard)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)


class AvailableSectionsView(APIView):
    """View for getting all available sections for dashboard placement.

    Returns only sections that don't have a dashboard yet, so frontend can show
    only available options in the dashboard creation wizard.
    """

    def get_permissions(self: "AvailableSectionsView") -> list:
        """Return permission classes for this view."""
        return [
            HasPermissionWithContext(
                "superset_integration.dashboard.create_dashboard",
                access_context="EMPLOYEE",
            ),
        ]

    def get(self: "AvailableSectionsView", request: Request) -> Response:
        """Get all available sections (sections without dashboards).

        Query parameters:
        - search: Search term to filter sections by name_en or name_ar (optional)

        Returns a list of sections that don't have a dashboard yet.
        Each section includes id, name_en, name_ar, description_en, description_ar, and available flag.
        """
        search_term = self._get_search_term(request)

        # Get all sections
        section_ct = ContentType.objects.get_for_model(ContentNode)
        sections_queryset = ContentNode.objects.filter(type="section").select_related(
            "section_meta",
        )

        # Apply search filter if provided
        if search_term:
            sections_queryset = sections_queryset.filter(
                Q(name_en__icontains=search_term) | Q(name_ar__icontains=search_term),
            )

        # Get all section IDs that already have dashboards
        sections_with_dashboards = set(
            Dashboard.objects.filter(
                content_type=section_ct,
            )
            .values_list("object_id", flat=True)
            .distinct(),
        )

        # Build list of available sections (sections without dashboards)
        result = {"sections": []}
        for section in sections_queryset:
            section_id_str = str(section.id)
            if section_id_str not in sections_with_dashboards:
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


class TopicSectionsWithDashboardsView(APIView):
    """Public API for listing sections that have dashboards, filtered by topic.

    Returns only sections that belong to the specified topic and have at least
    one dashboard connected to them. This endpoint is lightweight and does not
    include dashboard data to save bandwidth.

    Query parameters:
    - topic_id: ID of the topic ContentNode (required)

    Uses cached DB values for fast response. No authentication required.
    """

    permission_classes = [AllowAny]

    def get(
        self: "TopicSectionsWithDashboardsView",
        request: Request,
    ) -> Response:
        """Return sections that have dashboards, filtered by topic."""
        topic_id = request.query_params.get("topic_id")

        # Validate topic_id
        if not topic_id:
            raise ValidationError(
                {
                    "topic_id": [
                        "This field is required.",
                    ],
                },
                code="required",
            )

        # Get topic and verify it exists and is a topic
        try:
            topic = ContentNode.objects.get(id=topic_id, type="topic")
        except ContentNode.DoesNotExist:
            raise ValidationError(
                {
                    "topic_id": [
                        f"Topic with id '{topic_id}' not found",
                    ],
                },
                code="not_found",
            )

        # Get all sections that belong to this topic
        sections_queryset = (
            ContentNode.objects.filter(
                parent=topic,
                type="section",
            )
            .select_related("section_meta")
            .order_by("created_at")
        )

        if not sections_queryset.exists():
            return Response(
                {"sections": []},
                status=status.HTTP_200_OK,
            )

        # Get ContentType for sections
        section_ct = ContentType.objects.get_for_model(ContentNode)

        # Get all section IDs that have dashboards
        section_ids = list(
            sections_queryset.values_list("id", flat=True),
        )
        section_ids_str = [str(section_id) for section_id in section_ids]

        sections_with_dashboards = set(
            Dashboard.objects.filter(
                content_type=section_ct,
                object_id__in=section_ids_str,
            )
            .values_list("object_id", flat=True)
            .distinct(),
        )

        # Filter sections to only include those with dashboards
        sections_data = []
        for section in sections_queryset:
            section_id_str = str(section.id)
            if section_id_str in sections_with_dashboards:
                section_metadata = getattr(section, "section_meta", None)
                sections_data.append(
                    {
                        "id": section_id_str,
                        "name_en": section.name_en,
                        "name_ar": section.name_ar,
                        "description_en": section.description_en or None,
                        "description_ar": section.description_ar or None,
                        "icon": section_metadata.icon if section_metadata else None,
                    },
                )

        return Response(
            {"sections": sections_data},
            status=status.HTTP_200_OK,
        )


class DashboardRetrieveUpdateDestroyView(RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a specific Dashboard."""

    queryset = Dashboard.objects.all().select_related("content_type")
    serializer_class = DashboardDetailSerializer
    lookup_field = "id"

    def get_serializer_class(
        self: "DashboardRetrieveUpdateDestroyView",
    ) -> Type[Serializer]:
        """Return appropriate serializer based on HTTP method."""
        if self.request.method in ["PUT", "PATCH"]:
            return DashboardCreateUpdateSerializer
        return DashboardDetailSerializer

    def update(
        self: "DashboardRetrieveUpdateDestroyView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Update a Dashboard."""
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(
            instance,
            data=request.data,
            partial=partial,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        updated_instance = serializer.save()

        # Use detail serializer for response
        detail_serializer = DashboardDetailSerializer(updated_instance)
        return Response(detail_serializer.data)


# ============================================================
# =============== Dashboard Views (from dashboards) =========
# ============================================================


class AvailableDashboardsView(APIView):
    """List dashboards available from Superset (not yet published)."""

    def get(self: "AvailableDashboardsView", request: Request) -> Response:
        """Get list of available published dashboards from Superset."""
        try:
            # Filter for published dashboards using Superset API
            filters = {
                "filters": [
                    {
                        "col": "published",
                        "opr": "eq",
                        "value": True,
                    },
                ],
            }
            dashboards = SupersetClientManager.list_dashboards(filters)
            serializer = SupersetDashboardSerializer(dashboards, many=True)
            return Response(serializer.data)
        except Exception as e:
            return Response(
                {"error": f"Failed to fetch dashboards: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class PublishedDashboardsView(APIView):
    """List dashboards published into our app (Public Portal)."""

    def get(self: "PublishedDashboardsView", request: Request) -> Response:
        """Get list of published dashboards with embed UUIDs for public portal."""
        # Only return dashboards that have embed UUIDs (successfully published)
        dashboards = Dashboard.objects.filter(
            is_published=True,
            embed_uuid__isnull=False,
        ).exclude(embed_uuid="")

        serializer = PublishedDashboardSerializer(dashboards, many=True)
        return Response(serializer.data)


class EmbedTokenView(APIView):
    """Generate embed token for a published dashboard."""

    def get(self: "EmbedTokenView", request: Request, dashboard_id: str) -> Response:
        """Get embed token for a dashboard."""
        try:
            # Get the dashboard by its id (ULID)
            dashboard = get_object_or_404(
                Dashboard,
                id=dashboard_id,
                is_published=True,
            )
            # Check if dashboard has embed_uuid
            if not dashboard.embed_uuid:
                return Response(
                    {
                        "error": "Dashboard does not have embed UUID. Please enable embedding first.",
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Generate guest token for anonymous or authenticated users
            if request.user.is_authenticated:
                user_info = {
                    "username": request.user.username,
                    "user_id": str(request.user.id),
                }
            else:
                user_info = {
                    "username": "guest",
                    "user_id": "guest",
                }

            token_data = SupersetClientManager.generate_guest_token(
                dashboard.embed_uuid,
                user_info,
            )

            response_serializer = EmbedTokenSerializer(token_data)
            return Response(response_serializer.data)

        except Exception as e:
            return Response(
                {"error": f"Failed to generate embed token: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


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
                return Response(
                    {"error": "Dataset is not published (is_published=False)"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Convert superset_dataset_id (string) to int for Superset API
            try:
                superset_id = int(dataset.superset_dataset_id)
            except (ValueError, TypeError) as e:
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

            return Response(response_data)

        except Exception as e:
            return Response(
                {"error": f"Failed to fetch dataset data: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
