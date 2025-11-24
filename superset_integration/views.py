"""Views for superset_integration app API endpoints."""

import logging
from typing import Any, Dict, List, Optional, Type

from django.contrib.contenttypes.models import ContentType
from django.db.models import QuerySet
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import ListCreateAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import Serializer
from rest_framework.views import APIView

from content.models import ContentNode, Governorate, MainPage

from django.shortcuts import get_object_or_404

from .filters import DatasetFilter, KPIFilter
from .models import Dataset, KPI, KPIPlacement
from .serializers import (
    DatasetCreateSerializer,
    DatasetDetailSerializer,
    DatasetListSerializer,
    KPICreateUpdateSerializer,
    KPIDetailSerializer,
    KPIListSerializer,
    PublishDatasetSerializer,
    SupersetDatasetColumnsSerializer,
    SupersetDatasetSerializer,
)
from .superset_client import SupersetClientManager
from line_profiler import profile
logger = logging.getLogger(__name__)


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


class KPIListCreateView(ListCreateAPIView):
    """List and create KPIs with place-based filtering."""

    queryset = KPI.objects.all().prefetch_related("placements__content_type").order_by("-created_at")
    serializer_class = KPIListSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = KPIFilter

    def get(self: "KPIListCreateView", request: Request, *args: object, **kwargs: object) -> Response:
        """List KPIs with validation of place filter."""
        place = request.query_params.get("place")

        # Validate place parameter
        if not place:
            return Response(
                {"detail": ["The 'place' query parameter is required. Use 'place=main', 'place=gov&id=<id>', 'place=topic&id=<id>', or 'place=section&id=<id>'"]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Validate place type
        valid_places = ["main", "gov", "topic", "section"]
        if place not in valid_places:
            return Response(
                {"detail": [f"Invalid place type. Must be one of: {', '.join(valid_places)}"]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Validate required parameters based on place type
        if place in ["gov", "topic", "section"]:
            entity_id = request.query_params.get("id")
            if not entity_id:
                return Response(
                    {"detail": [f"The 'id' query parameter is required when place='{place}'. Example: ?place={place}&id=<entity_id>"]},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Call parent get method (ListAPIView.get)
        return super().get(request, *args, **kwargs)

    def get_serializer_class(self: "KPIListCreateView"):
        """Return appropriate serializer based on HTTP method."""
        if self.request.method == "POST":
            return KPICreateUpdateSerializer
        return KPIListSerializer

    def create(self: "KPIListCreateView", request: Request, *args: object, **kwargs: object) -> Response:
        """Create a new KPI."""
        serializer = self.get_serializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        kpi = serializer.save()

        # Use detail serializer for response
        detail_serializer = KPIDetailSerializer(kpi)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)


class KPIRetrieveUpdateDestroyView(RetrieveUpdateDestroyAPIView):
    """Retrieve, update, or delete a specific KPI."""

    queryset = KPI.objects.all().prefetch_related("placements__content_type")
    serializer_class = KPIDetailSerializer
    lookup_field = "id"

    def get_serializer_class(self):
        """Return appropriate serializer based on HTTP method."""
        if self.request.method in ["PUT", "PATCH"]:
            return KPICreateUpdateSerializer
        return KPIDetailSerializer

    def update(self: "KPIRetrieveUpdateDestroyView", request: Request, *args: object, **kwargs: object) -> Response:
        """Update a KPI."""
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
        detail_serializer = KPIDetailSerializer(updated_instance)
        return Response(detail_serializer.data)


class DatasetDataView(APIView):
    """Get actual data from a published dataset."""
    @profile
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

            # Get optional query context from request body
            query_context = request.data.get("query_context")

            # If no query context provided, build one from selected columns
            if not query_context and dataset.selected_columns:
                query_context = {
                    "datasource": {
                        "id": superset_id,
                        "type": "table",
                    },
                    "queries": [
                        {
                            "columns": dataset.selected_columns,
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

            # Get dataset data from Superset
            data = SupersetClientManager.get_dataset_data(
                superset_id,
                query_context,
            )

            return Response(data)

        except Exception as e:
            return Response(
                {"error": f"Failed to fetch dataset data: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
