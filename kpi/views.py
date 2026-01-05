"""Views for kpi app API endpoints."""

import logging
from datetime import datetime
from typing import Any, Dict, Optional, Type

from django.contrib.contenttypes.models import ContentType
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

from content.models import ContentNode, Governorate, MainPage
from identity.permissions import HasPermissionWithContext
from kpi.models import KPI, KPIPlacement, KPIWithTrends, KPIWithTrendsPlacement

from .filters import KPIFilter, KPIWithTrendsFilter
from .serializers import KPIWithTrendsPublicSerializer  # noqa: F401
from .serializers import TopicsPublicResponseSerializer  # noqa: F401
from .serializers import (  # noqa: F401
    AvailablePlacementsResponseSerializer,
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

    queryset = (
        KPI.objects.all()
        .prefetch_related("placements__content_type")
        .order_by("-created_at")
    )
    serializer_class = KPIListSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = KPIFilter
    permission_classes = [AllowAny]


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
        KPI.objects.all()
        .prefetch_related("placements__content_type")
        .order_by("-created_at")
    )
    serializer_class = KPIAdminListSerializer
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = KPIFilter

    def get_permissions(
        self: "KPIAdminListCreateView",
    ) -> list[BasePermission]:
        """Return permission classes based on HTTP method."""
        if self.request.method == "GET":
            # List action
            return [
                HasPermissionWithContext(
                    "kpi.kpi.list_kpis",
                    access_context="EMPLOYEE",
                ),
            ]
        elif self.request.method == "POST":
            # Create action
            return [
                HasPermissionWithContext(
                    "kpi.kpi.create_kpi",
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

        # Use admin detail serializer for response
        detail_serializer = KPIAdminDetailSerializer(kpi)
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
            # Public access - no authentication required
            return [
                HasPermissionWithContext(
                    "kpi.kpi.view_kpi",
                    access_context="EMPLOYEE",
                ),
            ]
        elif self.request.method in ["PUT", "PATCH"]:
            return [
                HasPermissionWithContext(
                    "kpi.kpi.update_kpi",
                    access_context="EMPLOYEE",
                ),
            ]
        elif self.request.method == "DELETE":
            return [
                HasPermissionWithContext(
                    "kpi.kpi.delete_kpi",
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
        serializer = self.get_serializer(
            instance,
            data=request.data,
            partial=partial,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        updated_instance = serializer.save()

        # Use admin detail serializer for response
        detail_serializer = KPIAdminDetailSerializer(updated_instance)
        return Response(detail_serializer.data)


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
                "kpi.kpi.view_kpi",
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
                "kpi.kpi.update_kpi",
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
                "kpi.kpi.create_kpi",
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

    Supports:
    - Pagination: limit/offset (default limit: 20)
    - Search: name_en, name_ar, description_en, description_ar, superset_chart_id
    """

    queryset = (
        KPIWithTrends.objects.all()
        .prefetch_related("placements__content_type", "placements__topic")
        .order_by("-created_at")
    )
    serializer_class = KPIWithTrendsListSerializer
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = KPIWithTrendsFilter

    def get_permissions(
        self: "KPIWithTrendsAdminListCreateView",
    ) -> list[BasePermission]:
        """Return permission classes based on HTTP method."""
        if self.request.method == "GET":
            # List action
            return [
                HasPermissionWithContext(
                    "kpi.kpiwithtrends.list_kpiwithtrends",
                    access_context="EMPLOYEE",
                ),
            ]
        elif self.request.method == "POST":
            # Create action
            return [
                HasPermissionWithContext(
                    "kpi.kpiwithtrends.create_kpiwithtrends",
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

        # Use admin detail serializer for response
        detail_serializer = KPIWithTrendsDetailSerializer(kpi_with_trends)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)


class KPIWithTrendsAdminRetrieveUpdateDestroyView(RetrieveUpdateDestroyAPIView):
    """Admin view for retrieving, updating, or deleting a specific KPI With Trends.

    Uses cached DB values for fast response. No Superset calls.
    Requires EMPLOYEE context with appropriate permissions.
    """

    queryset = KPIWithTrends.objects.all().prefetch_related(
        "placements__content_type",
        "placements__topic",
    )
    serializer_class = KPIWithTrendsDetailSerializer
    lookup_field = "id"

    def get_permissions(
        self: "KPIWithTrendsAdminRetrieveUpdateDestroyView",
    ) -> list[BasePermission]:
        """Return permission classes based on action."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "kpi.kpiwithtrends.view_kpiwithtrends",
                    access_context="EMPLOYEE",
                ),
            ]
        elif self.request.method in ["PUT", "PATCH"]:
            return [
                HasPermissionWithContext(
                    "kpi.kpiwithtrends.update_kpiwithtrends",
                    access_context="EMPLOYEE",
                ),
            ]
        elif self.request.method == "DELETE":
            return [
                HasPermissionWithContext(
                    "kpi.kpiwithtrends.delete_kpiwithtrends",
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
        serializer = self.get_serializer(
            instance,
            data=request.data,
            partial=partial,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        updated_instance = serializer.save()

        # Use admin detail serializer for response
        detail_serializer = KPIWithTrendsDetailSerializer(updated_instance)
        return Response(detail_serializer.data)


class KPIWithTrendsAdminAvailableTopicsView(APIView):
    """Admin view for listing topics that have at least one KPI With Trends placement.

    This endpoint is useful for populating dropdowns in the frontend.
    Returns unique topics that have KPIWithTrends placements.

    Requires EMPLOYEE context with appropriate permissions.
    """

    def get_permissions(
        self: "KPIWithTrendsAdminAvailableTopicsView",
    ) -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "kpi.kpiwithtrends.list_kpiwithtrends",
                access_context="EMPLOYEE",
            ),
        ]

    def get(
        self: "KPIWithTrendsAdminAvailableTopicsView",
        request: Request,
    ) -> Response:
        """Return list of topics that have KPI With Trends placements."""
        # Get all unique topic IDs from placements
        topic_ids = KPIWithTrendsPlacement.objects.values_list(
            "topic_id",
            flat=True,
        ).distinct()

        # Get topics
        topics = ContentNode.objects.filter(
            id__in=topic_ids,
            type="topic",
        ).order_by("name_en")

        # Serialize topics
        topics_data = [
            {
                "id": str(topic.id),
                "name_en": topic.name_en,
                "name_ar": topic.name_ar,
            }
            for topic in topics
        ]

        return Response(
            topics_data,
            status=status.HTTP_200_OK,
        )


class KPIWithTrendsAdminAvailablePlacementsView(APIView):
    """Admin view for listing available (place, topic) combinations for KPI With Trends.

    Returns places (main page and governorates) with their available topics.
    A topic is available for a place if the (place, topic) combination has less than 8 KPIs.

    This endpoint is useful for populating placement selection in the frontend.
    The response is grouped by place, making it easy for users to:
    1. Select a place (main page or governorate)
    2. See which topics are available for that place
    3. Select a topic

    Requires EMPLOYEE context with appropriate permissions.
    """

    def get_permissions(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
    ) -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "kpi.kpiwithtrends.create_kpiwithtrends",
                access_context="EMPLOYEE",
            ),
        ]

    def get(
        self: "KPIWithTrendsAdminAvailablePlacementsView",
        request: Request,
    ) -> Response:
        """Return available (place, topic) combinations grouped by place."""
        result = {}

        # Get all topics (we'll check availability for each place)
        all_topics = ContentNode.objects.filter(type="topic").order_by("name_en")

        # Get content types
        mainpage_ct = ContentType.objects.get_for_model(MainPage)
        gov_ct = ContentType.objects.get_for_model(Governorate)

        # Process Main Page
        main_page = MainPage.objects.first()
        if main_page:
            available_topics = []
            for topic in all_topics:
                # Count existing KPI With Trends for this (main, topic) combination
                current_count = KPIWithTrendsPlacement.objects.filter(
                    content_type=mainpage_ct,
                    object_id=str(main_page.id),
                    topic=topic,
                ).count()

                # Topic is available if less than 8 KPIs
                if current_count < 8:
                    available_topics.append(
                        {
                            "id": str(topic.id),
                            "name_en": topic.name_en,
                            "name_ar": topic.name_ar,
                            "current_count": current_count,
                            "available": True,
                            "max_allowed": 8,
                        },
                    )

            if available_topics:
                result["main"] = {
                    "id": str(main_page.id),
                    "name_en": "Main Page",
                    "name_ar": "الصفحة الرئيسية",
                    "topics": available_topics,
                }

        # Process Governorates
        for governorate in Governorate.objects.all().order_by("name_en"):
            available_topics = []
            for topic in all_topics:
                # Count existing KPI With Trends for this (governorate, topic) combination
                current_count = KPIWithTrendsPlacement.objects.filter(
                    content_type=gov_ct,
                    object_id=str(governorate.id),
                    topic=topic,
                ).count()

                # Topic is available if less than 8 KPIs
                if current_count < 8:
                    available_topics.append(
                        {
                            "id": str(topic.id),
                            "name_en": topic.name_en,
                            "name_ar": topic.name_ar,
                            "current_count": current_count,
                            "available": True,
                            "max_allowed": 8,
                        },
                    )

            # Only include governorate if it has at least one available topic
            if available_topics:
                result["governorates"] = result.get("governorates", [])
                result["governorates"].append(
                    {
                        "id": str(governorate.id),
                        "name_en": governorate.name_en,
                        "name_ar": governorate.name_ar,
                        "topics": available_topics,
                    },
                )

        # Serialize and return
        response_serializer = KPIWithTrendsAvailablePlacementsResponseSerializer(
            data=result,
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

    def get_permissions(
        self: "KPIWithTrendsAdminPreviewChartView",
    ) -> list[BasePermission]:
        """Return permission classes for this view."""
        return [
            HasPermissionWithContext(
                "kpi.kpiwithtrends.create_kpiwithtrends",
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
    """

    queryset = KPIWithTrends.objects.all()
    lookup_field = "id"
    permission_classes = [AllowAny]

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

    Returns only basic topic information (id, names, description, icon).
    Does NOT include KPI data to save bandwidth.

    Query parameters:
    - place: "main" or "gov" (required)
    - place_id: ID of governorate (required if place="gov" and gov_code is not provided)
    - gov_code: Code of governorate (optional, alternative to place_id when place="gov")

    Uses cached DB values for fast response. No authentication required.
    """

    permission_classes = [AllowAny]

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
        placements = get_placements_queryset(place, place_id, gov_code=gov_code)

        # Get unique topics from placements
        topic_ids = placements.values_list("topic_id", flat=True).distinct()

        if not topic_ids:
            return Response(
                {"topics": []},
                status=status.HTTP_200_OK,
            )

        # Get topics with their metadata and sections
        topics = (
            ContentNode.objects.filter(
                id__in=topic_ids,
                type="topic",
            )
            .select_related("topic_meta")
            .prefetch_related(
                "children__section_meta",
            )
            .order_by("created_at")
        )

        # Build response with basic topic info and sections
        topics_data = []
        for topic in topics:
            # Get metadata if exists
            metadata = getattr(topic, "topic_meta", None)

            # Get sections for this topic
            sections = topic.children.filter(type="section").order_by("created_at")
            sections_data = []
            for section in sections:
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

        # Serialize and return
        response_serializer = TopicsPublicResponseSerializer(
            data={"topics": topics_data},
        )
        response_serializer.is_valid(raise_exception=True)

        return Response(
            response_serializer.validated_data,
            status=status.HTTP_200_OK,
        )


class KPIWithTrendsPublicTopicKPIsView(APIView):
    """Public API for listing KPI With Trends for a specific topic, filtered by place.

    Returns KPI With Trends data for a specific topic on a specific place.
    This endpoint is called after the user selects a topic from the topics list.

    Query parameters:
    - place: "main" or "gov" (required)
    - place_id: ID of governorate (required if place="gov" and gov_code is not provided)
    - gov_code: Code of governorate (optional, alternative to place_id when place="gov")
    - topic_id: ID of the topic (required)

    Uses cached DB values for fast response. No authentication required.
    """

    permission_classes = [AllowAny]

    def get(
        self: "KPIWithTrendsPublicTopicKPIsView",
        request: Request,
    ) -> Response:
        """Return KPI With Trends for a specific topic, filtered by place."""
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

        # Get placements for this topic and place
        placements = get_placements_queryset(
            place,
            place_id,
            topic_id=topic_id,
            gov_code=gov_code,
        )

        # Extract KPIs from placements
        kpis = [
            placement.kpi_with_trends
            for placement in placements.prefetch_related("kpi_with_trends")
        ]

        # Serialize KPIs
        kpis_data = KPIWithTrendsPublicSerializer(kpis, many=True).data

        return Response(
            {"kpis": kpis_data},
            status=status.HTTP_200_OK,
        )
