"""FilterSets for kpi app."""

import django_filters
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q, QuerySet

from content.models import ContentNode, Governorate, MainPage

from .models import KPI, KPIPlacement


class KPIFilter(django_filters.FilterSet):
    """Filters for KPI list endpoint.

    Supported query params:
    - place: string (optional) - Filter by placement type: 'main', 'gov', 'topic', 'section'
    - id: string (conditional) - Required when place='gov', 'topic', or 'section'. Entity ID
    - search: string (optional) - Search in name_en, name_ar, description_en, description_ar, superset_chart_id
    - refresh_period: string (optional) - Filter by refresh period: 'year' or 'quarter'

    If place is not provided, returns all KPIs.
    """

    place = django_filters.CharFilter(method="filter_by_place")
    id = django_filters.CharFilter(method="filter_by_entity_id")
    search = django_filters.CharFilter(method="filter_search")
    refresh_period = django_filters.CharFilter(
        field_name="refresh_period",
        lookup_expr="exact",
    )

    class Meta:
        """Meta options."""

        model = KPI
        fields = ["place", "id", "search", "refresh_period"]

    def filter_queryset(self: "KPIFilter", queryset: QuerySet[KPI]) -> QuerySet[KPI]:
        """Apply filters. If place is not provided, return all KPIs."""
        # Call parent filter_queryset to apply filters
        # If place is not provided, filter_by_place will return the original queryset
        return super().filter_queryset(queryset)

    def filter_by_place(  # noqa: C901
        self: "KPIFilter",
        queryset: QuerySet[KPI],
        name: str,
        value: str,
    ) -> QuerySet[KPI]:
        """Filter KPIs by placement type. If place is not provided, return all KPIs."""
        if not value:
            # If place is not provided, return all KPIs (no filtering)
            return queryset

        place = value.lower()

        if place == "main":
            # Get MainPage content type
            mainpage_ct = ContentType.objects.get_for_model(MainPage)
            # Get all MainPage IDs (should be only one)
            mainpage_ids = MainPage.objects.values_list("id", flat=True)
            # Filter KPIs that have placements on MainPage
            placement_ids = KPIPlacement.objects.filter(
                content_type=mainpage_ct,
                object_id__in=mainpage_ids,
            ).values_list("kpi_id", flat=True)
            return queryset.filter(id__in=placement_ids)

        elif place == "gov":
            # Get entity_id from request
            entity_id = self.request.query_params.get("id")
            if not entity_id:
                return KPI.objects.none()

            # Get Governorate by id
            try:
                governorate = Governorate.objects.get(id=entity_id)
            except Governorate.DoesNotExist:
                return KPI.objects.none()

            # Get Governorate content type
            gov_ct = ContentType.objects.get_for_model(Governorate)
            # Filter KPIs that have placements on this Governorate
            placement_ids = KPIPlacement.objects.filter(
                content_type=gov_ct,
                object_id=str(governorate.id),
            ).values_list("kpi_id", flat=True)
            return queryset.filter(id__in=placement_ids)

        elif place in ["topic", "section"]:
            # Get entity_id from request
            entity_id = self.request.query_params.get("id")
            if not entity_id:
                return KPI.objects.none()

            # Get ContentNode by id and verify type
            try:
                content_node = ContentNode.objects.get(id=entity_id)
                if place == "topic" and content_node.type != "topic":
                    return KPI.objects.none()
                if place == "section" and content_node.type != "section":
                    return KPI.objects.none()
            except ContentNode.DoesNotExist:
                return KPI.objects.none()

            # Get ContentNode content type
            contentnode_ct = ContentType.objects.get_for_model(ContentNode)
            # Filter KPIs that have placements on this ContentNode
            placement_ids = KPIPlacement.objects.filter(
                content_type=contentnode_ct,
                object_id=entity_id,
            ).values_list("kpi_id", flat=True)
            return queryset.filter(id__in=placement_ids)

        # Invalid place type
        return KPI.objects.none()

    def filter_by_entity_id(
        self: "KPIFilter",
        queryset: QuerySet[KPI],
        name: str,
        value: str,
    ) -> QuerySet[KPI]:
        """This filter method is handled by filter_by_place - just return queryset as is."""
        # The actual filtering is done in filter_by_place based on place type
        # This method exists to satisfy the FilterSet interface
        return queryset

    def filter_search(
        self: "KPIFilter",
        queryset: QuerySet[KPI],
        name: str,
        value: str,
    ) -> QuerySet[KPI]:
        """Search in name_en, name_ar, description_en, description_ar, and superset_chart_id."""
        if not value:
            return queryset

        return queryset.filter(
            Q(name_en__icontains=value)
            | Q(name_ar__icontains=value)
            | Q(description_en__icontains=value)
            | Q(description_ar__icontains=value)
            | Q(superset_chart_id__icontains=value),
        )
