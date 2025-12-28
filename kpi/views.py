"""Views for kpi app API endpoints."""

import logging
from datetime import datetime
from typing import Type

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
from kpi.models import KPI, KPIPlacement

from .filters import KPIFilter
from .serializers import (
    AvailablePlacementsResponseSerializer,
    KPIAdminDetailSerializer,
    KPIAdminListSerializer,
    KPIAdminRefreshSerializer,
    KPICreateUpdateSerializer,
    KPIListSerializer,
    _extract_kpi_value_from_chart,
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
            value = _extract_kpi_value_from_chart(kpi.superset_chart_id)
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
            new_value = _extract_kpi_value_from_chart(kpi.superset_chart_id)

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
