"""FilterSets for kpi app."""

import django_filters
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q, QuerySet

from content.models import ContentNode, Governorate, MainPage

from .models import KPIWithTrends  # noqa: F401
from .models import KPIWithTrendsPlacement  # noqa: F401
from .models import KPI, KPIPlacement


class KPIFilter(django_filters.FilterSet):
    """Filters for KPI list endpoint.

    Supported query params:
    - place: string (optional) - Filter by placement type: 'main', 'gov', 'topic', 'section'
    - id: string (conditional) - Required when place='gov', 'topic', or 'section'. Entity ID
    - gov_code: string (optional) - Filter by governorate code (e.g., 'AM', 'IR')
    - search: string (optional) - Search in name_en, name_ar, description_en, description_ar, superset_chart_id
    - refresh_period: string (optional) - Filter by refresh period: 'year' or 'quarter'

    If place is not provided, returns all KPIs.
    """

    place = django_filters.CharFilter(method="filter_by_place")
    id = django_filters.CharFilter(method="filter_by_entity_id")
    gov_code = django_filters.CharFilter(method="filter_by_gov_code")
    search = django_filters.CharFilter(method="filter_search")
    refresh_period = django_filters.CharFilter(
        field_name="refresh_period",
        lookup_expr="exact",
    )

    class Meta:
        """Meta options."""

        model = KPI
        fields = ["place", "id", "gov_code", "search", "refresh_period"]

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

    def filter_by_gov_code(
        self: "KPIFilter",
        queryset: QuerySet[KPI],
        name: str,
        value: str,
    ) -> QuerySet[KPI]:
        """Filter KPIs by governorate code."""
        if not value:
            return queryset

        # Get Governorate by code
        try:
            governorate = Governorate.objects.get(code=value)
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


class KPIWithTrendsFilter(django_filters.FilterSet):
    """Filters for KPI With Trends list endpoint.

    Supported query params:
    - place: string (optional) - Filter by placement type: 'main' or 'gov'
    - place_id: string (optional) - ID of MainPage or Governorate (required if place is provided)
    - topic_id: string (optional) - ID of the topic ContentNode
    - search: string (optional) - Search in name_en, name_ar, description_en, description_ar, superset_chart_id

    Examples:
    - Filter by place only: ?place=main
    - Filter by topic only: ?topic_id=01JDQKTOPIC00000000001
    - Filter by place + topic: ?place=main&place_id=01JDQKMAINPAGE0000000001&topic_id=01JDQKTOPIC00000000001
    - Filter by governorate + topic: ?place=gov&place_id=01JDQKGOV000000000001&topic_id=01JDQKTOPIC00000000001
    """

    place = django_filters.CharFilter(method="filter_by_place")
    place_id = django_filters.CharFilter(method="filter_by_place_id")
    topic_id = django_filters.CharFilter(method="filter_by_topic")
    search = django_filters.CharFilter(method="filter_search")

    class Meta:
        """Meta options."""

        model = KPIWithTrends
        fields = ["place", "place_id", "topic_id", "search"]

    def filter_queryset(
        self: "KPIWithTrendsFilter",
        queryset: QuerySet[KPIWithTrends],
    ) -> QuerySet[KPIWithTrends]:
        """Apply filters."""
        return super().filter_queryset(queryset)

    def filter_by_place(
        self: "KPIWithTrendsFilter",
        queryset: QuerySet[KPIWithTrends],
        name: str,
        value: str,
    ) -> QuerySet[KPIWithTrends]:
        """Filter KPI With Trends by placement type (main or gov)."""
        if not value:
            return queryset

        place = value.lower()

        if place == "main":
            # Get MainPage content type
            mainpage_ct = ContentType.objects.get_for_model(MainPage)
            # Get all MainPage IDs (should be only one)
            mainpage_ids = MainPage.objects.values_list("id", flat=True)
            # Filter KPIWithTrends that have placements on MainPage
            placement_ids = KPIWithTrendsPlacement.objects.filter(
                content_type=mainpage_ct,
                object_id__in=[str(mid) for mid in mainpage_ids],
            ).values_list("kpi_with_trends_id", flat=True)
            return queryset.filter(id__in=placement_ids)

        elif place == "gov":
            # Get place_id from request (optional for gov)
            place_id = self.request.query_params.get("place_id")
            gov_ct = ContentType.objects.get_for_model(Governorate)
            if not place_id:
                # If place=gov but no place_id, return all KPIs connected to any governorate
                placement_ids = KPIWithTrendsPlacement.objects.filter(
                    content_type=gov_ct,
                ).values_list("kpi_with_trends_id", flat=True)
                return queryset.filter(id__in=placement_ids)

            # Get Governorate by id
            try:
                Governorate.objects.get(id=place_id)
            except Governorate.DoesNotExist:
                return KPIWithTrends.objects.none()

            # Filter KPIWithTrends that have placements on this Governorate
            placement_ids = KPIWithTrendsPlacement.objects.filter(
                content_type=gov_ct,
                object_id=place_id,
            ).values_list("kpi_with_trends_id", flat=True)
            return queryset.filter(id__in=placement_ids)

        # Invalid place type
        return KPIWithTrends.objects.none()

    def filter_by_place_id(
        self: "KPIWithTrendsFilter",
        queryset: QuerySet[KPIWithTrends],
        name: str,
        value: str,
    ) -> QuerySet[KPIWithTrends]:
        """Filter by place_id (MainPage or Governorate ID).

        This works in conjunction with filter_by_place.
        If place=main, filters by MainPage ID.
        If place=gov, filters by Governorate ID.
        """
        if not value:
            return queryset

        # Get place type from request
        place = self.request.query_params.get("place", "").lower()

        if place == "main":
            # Get MainPage content type
            mainpage_ct = ContentType.objects.get_for_model(MainPage)
            # Verify MainPage exists
            try:
                MainPage.objects.get(id=value)
            except MainPage.DoesNotExist:
                return KPIWithTrends.objects.none()

            # Filter KPIWithTrends that have placements on this MainPage
            placement_ids = KPIWithTrendsPlacement.objects.filter(
                content_type=mainpage_ct,
                object_id=value,
            ).values_list("kpi_with_trends_id", flat=True)
            return queryset.filter(id__in=placement_ids)

        elif place == "gov":
            # Get Governorate content type
            gov_ct = ContentType.objects.get_for_model(Governorate)
            # Verify Governorate exists
            try:
                Governorate.objects.get(id=value)
            except Governorate.DoesNotExist:
                return KPIWithTrends.objects.none()

            # Filter KPIWithTrends that have placements on this Governorate
            placement_ids = KPIWithTrendsPlacement.objects.filter(
                content_type=gov_ct,
                object_id=value,
            ).values_list("kpi_with_trends_id", flat=True)
            return queryset.filter(id__in=placement_ids)

        # If place is not specified, we can't determine which model to use
        # Return queryset as is (no filtering)
        return queryset

    def filter_by_topic(
        self: "KPIWithTrendsFilter",
        queryset: QuerySet[KPIWithTrends],
        name: str,
        value: str,
    ) -> QuerySet[KPIWithTrends]:
        """Filter KPI With Trends by topic ID."""
        if not value:
            return queryset

        # Verify topic exists and is a topic
        try:
            topic = ContentNode.objects.get(id=value, type="topic")
        except ContentNode.DoesNotExist:
            return KPIWithTrends.objects.none()

        # Filter KPIWithTrends that have placements with this topic
        placement_ids = KPIWithTrendsPlacement.objects.filter(
            topic=topic,
        ).values_list("kpi_with_trends_id", flat=True)
        return queryset.filter(id__in=placement_ids)

    def filter_search(
        self: "KPIWithTrendsFilter",
        queryset: QuerySet[KPIWithTrends],
        name: str,
        value: str,
    ) -> QuerySet[KPIWithTrends]:
        """Search in name_en, name_ar, description_en and description_ar."""
        if not value:
            return queryset

        return queryset.filter(
            Q(name_en__icontains=value)
            | Q(name_ar__icontains=value)
            | Q(description_en__icontains=value)
            | Q(description_ar__icontains=value),
        )
