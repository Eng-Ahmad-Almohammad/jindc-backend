"""FilterSets for superset_integration app."""

import django_filters
from django.contrib.contenttypes.models import ContentType
from django.db.models import QuerySet

from content.models import ContentNode, Governorate, MainPage

from .models import KPI, Dashboard, Dataset, KPIPlacement


class DatasetFilter(django_filters.FilterSet):
    """Filters for Dataset list endpoint.

    Supported query params:
    - is_published: bool
    """

    is_published = django_filters.BooleanFilter(field_name="is_published")

    class Meta:
        """Meta options."""

        model = Dataset
        fields = ["is_published"]


class KPIFilter(django_filters.FilterSet):
    """Filters for KPI list endpoint.

    Supported query params:
    - place: string (required) - Filter by placement type: 'main', 'gov', 'topic', 'section'
    - id: string (conditional) - Required when place='gov', 'topic', or 'section'. Entity ID
    """

    place = django_filters.CharFilter(method="filter_by_place")
    id = django_filters.CharFilter(method="filter_by_entity_id")

    class Meta:
        """Meta options."""

        model = KPI
        fields = ["place", "id"]

    def filter_queryset(self: "KPIFilter", queryset: QuerySet[KPI]) -> QuerySet[KPI]:
        """Override to ensure place parameter is required."""
        # Check if place parameter is provided
        place = self.request.query_params.get("place")
        if not place:
            # Place parameter is required - return empty queryset
            return KPI.objects.none()

        # Call parent filter_queryset to apply filters
        return super().filter_queryset(queryset)

    def filter_by_place(  # noqa: C901
        self: "KPIFilter",
        queryset: QuerySet[KPI],
        name: str,
        value: str,
    ) -> QuerySet[KPI]:
        """Filter KPIs by placement type."""
        if not value:
            # If place is not provided, return empty queryset to prevent returning all KPIs
            return KPI.objects.none()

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


class DashboardFilter(django_filters.FilterSet):
    """Filters for Dashboard list endpoint.

    Supported query params:
    - place: string (optional) - Filter by entity type: 'main', 'gov', 'topic', 'section', 'folder'
    - id: string (conditional) - Required when place='gov', 'topic', 'section', or 'folder'. Entity ID
    - is_published: boolean (optional) - Filter by published status
    """

    place = django_filters.CharFilter(method="filter_by_place")
    id = django_filters.CharFilter(method="filter_by_entity_id")
    is_published = django_filters.BooleanFilter(field_name="is_published")

    class Meta:
        """Meta options."""

        model = Dashboard
        fields = ["place", "id", "is_published"]

    def filter_queryset(
        self: "DashboardFilter",
        queryset: QuerySet[Dashboard],
    ) -> QuerySet[Dashboard]:
        """Override to apply optional place filter and other filters."""
        # Always call parent filter_queryset to apply all filters (including is_published)
        # The place filter is handled in filter_by_place method
        return super().filter_queryset(queryset)

    def filter_by_place(  # noqa: C901
        self: "DashboardFilter",
        queryset: QuerySet[Dashboard],
        name: str,
        value: str,
    ) -> QuerySet[Dashboard]:
        """Filter Dashboards by entity type."""
        if not value:
            # If place is not provided, return all dashboards (no filtering)
            return queryset

        place = value.lower()

        if place == "main":
            # Get MainPage content type
            mainpage_ct = ContentType.objects.get_for_model(MainPage)
            # Get all MainPage IDs (should be only one)
            mainpage_ids = MainPage.objects.values_list("id", flat=True)
            # Filter Dashboards that belong to MainPage
            return queryset.filter(
                content_type=mainpage_ct,
                object_id__in=[str(mid) for mid in mainpage_ids],
            )

        elif place == "gov":
            # Get entity_id from request
            entity_id = self.request.query_params.get("id")
            if not entity_id:
                return Dashboard.objects.none()

            # Get Governorate by id
            try:
                governorate = Governorate.objects.get(id=entity_id)
            except Governorate.DoesNotExist:
                return Dashboard.objects.none()

            # Get Governorate content type
            gov_ct = ContentType.objects.get_for_model(Governorate)
            # Filter Dashboards that belong to this Governorate
            return queryset.filter(
                content_type=gov_ct,
                object_id=str(governorate.id),
            )

        elif place in ["topic", "section", "folder"]:
            # Get entity_id from request
            entity_id = self.request.query_params.get("id")
            if not entity_id:
                return Dashboard.objects.none()

            # Get ContentNode by id and verify type
            try:
                content_node = ContentNode.objects.get(id=entity_id)
                if place == "topic" and content_node.type != "topic":
                    return Dashboard.objects.none()
                if place == "section" and content_node.type != "section":
                    return Dashboard.objects.none()
                if place == "folder" and content_node.type != "folder":
                    return Dashboard.objects.none()
            except ContentNode.DoesNotExist:
                return Dashboard.objects.none()

            # Get ContentNode content type
            contentnode_ct = ContentType.objects.get_for_model(ContentNode)
            # Filter Dashboards that belong to this ContentNode
            return queryset.filter(
                content_type=contentnode_ct,
                object_id=entity_id,
            )

        # Invalid place type
        return Dashboard.objects.none()

    def filter_by_entity_id(
        self: "DashboardFilter",
        queryset: QuerySet[Dashboard],
        name: str,
        value: str,
    ) -> QuerySet[Dashboard]:
        """This filter method is handled by filter_by_place - just return queryset as is."""
        # The actual filtering is done in filter_by_place based on place type
        # This method exists to satisfy the FilterSet interface
        return queryset
