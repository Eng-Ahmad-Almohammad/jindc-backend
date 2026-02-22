"""FilterSets for kpi app."""

import django_filters
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q, QuerySet

from content.models import ContentNode, Governorate, MainPage
from workflow.utils import filter_queryset_by_workflow_status

from .models import KPIWithTrendsPlacement  # noqa: F401
from .models import KPI, GovernorateKPI, KPIPlacement, KPIWithTrends  # noqa: F401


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


class KPIAdminFilter(KPIFilter):
    """Admin-only filters for KPI list endpoint.

    Extends KPIFilter with additional admin-only filters:
    - workflow_status: Filter by workflow status (published, draft, not_submitted, under_review)
    """

    workflow_status = django_filters.ChoiceFilter(
        method="filter_by_workflow_status",
        choices=[
            ("published", "Published"),
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("under_review", "Under Review"),
            ("rejected", "Rejected"),
        ],
    )

    class Meta:
        """Meta options."""

        model = KPI
        fields = [
            "place",
            "id",
            "gov_code",
            "search",
            "refresh_period",
            "workflow_status",
        ]

    def filter_by_workflow_status(
        self: "KPIAdminFilter",
        queryset: QuerySet[KPI],
        name: str,
        value: str,
    ) -> QuerySet[KPI]:
        """Filter KPIs by workflow status (from KPI perspective).

        Supported values:
        - 'published': KPIs with completed workflow (status=completed)
        - 'draft': KPIs not submitted yet OR returned to submitter (workflow status=draft)
        - 'submitted': KPIs that have been submitted but not yet claimed (workflow status=submitted)
        - 'under_review': KPIs with active or paused workflow (status=active or paused)
        - 'rejected': KPIs with cancelled workflow (status=cancelled)
        """
        return filter_queryset_by_workflow_status(KPI, queryset, value)


class KPIWithTrendsFilter(django_filters.FilterSet):
    """Filters for KPI With Trends list endpoint.

    Business Rules:
    - Main Page and Governorate: Can only have placements with topics (type="topic")
    - Topic detail pages: Can only have placements with sections (type="section") where parent is the topic

    Supported query params:
    - place: string (optional) - Filter by placement type: 'main', 'gov', or 'topic'
    - place_id: string (optional) - ID of MainPage, Governorate, or Topic ContentNode (required for 'gov' and 'topic')
    - topic_id: string (optional) - ID of the topic or section ContentNode
      - For 'main' and 'gov': must be a topic (type="topic")
      - For 'topic': must be a section (type="section") where parent is the topic
    - search: string (optional) - Search in name_en, name_ar, description_en, description_ar, superset_chart_id

    Examples:
    - Filter by place only: ?place=main
    - Filter by topic/section only: ?topic_id=01JDQKTOPIC00000000001
    - Filter by place + topic/section: ?place=main&place_id=01JDQKMAINPAGE0000000001&topic_id=01JDQKTOPIC00000000001
    - Filter by topic detail page: ?place=topic&place_id=01JDQKTOPIC00000000001&topic_id=01JDQKSECTION0000000001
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
        """Filter KPI With Trends by placement type (main, gov, or topic)."""
        if not value:
            return queryset

        place = value.lower()

        if place == "main":
            return self._filter_by_main_place(queryset)
        elif place == "gov":
            return self._filter_by_gov_place(queryset)
        elif place == "topic":
            return self._filter_by_topic_place(queryset)

        # Invalid place type
        return KPIWithTrends.objects.none()

    def _filter_by_main_place(
        self: "KPIWithTrendsFilter",
        queryset: QuerySet[KPIWithTrends],
    ) -> QuerySet[KPIWithTrends]:
        """Filter by Main Page place."""
        mainpage_ct = ContentType.objects.get_for_model(MainPage)
        mainpage_ids = MainPage.objects.values_list("id", flat=True)
        # Business rule: Main Page only has topics
        placement_ids = KPIWithTrendsPlacement.objects.filter(
            content_type=mainpage_ct,
            object_id__in=[str(mid) for mid in mainpage_ids],
            topic__type="topic",
        ).values_list("kpi_with_trends_id", flat=True)
        return queryset.filter(id__in=placement_ids)

    def _filter_by_gov_place(
        self: "KPIWithTrendsFilter",
        queryset: QuerySet[KPIWithTrends],
    ) -> QuerySet[KPIWithTrends]:
        """Filter by Governorate place."""
        place_id = self.request.query_params.get("place_id")
        gov_ct = ContentType.objects.get_for_model(Governorate)

        if not place_id:
            # Business rule: Governorate only has topics
            placement_ids = KPIWithTrendsPlacement.objects.filter(
                content_type=gov_ct,
                topic__type="topic",
            ).values_list("kpi_with_trends_id", flat=True)
            return queryset.filter(id__in=placement_ids)

        try:
            Governorate.objects.get(id=place_id)
        except Governorate.DoesNotExist:
            return KPIWithTrends.objects.none()

        # Business rule: Governorate only has topics
        placement_ids = KPIWithTrendsPlacement.objects.filter(
            content_type=gov_ct,
            object_id=place_id,
            topic__type="topic",
        ).values_list("kpi_with_trends_id", flat=True)
        return queryset.filter(id__in=placement_ids)

    def _filter_by_topic_place(
        self: "KPIWithTrendsFilter",
        queryset: QuerySet[KPIWithTrends],
    ) -> QuerySet[KPIWithTrends]:
        """Filter by Topic detail page place."""
        place_id = self.request.query_params.get("place_id")
        if not place_id:
            return KPIWithTrends.objects.none()

        try:
            topic_node = ContentNode.objects.get(id=place_id, type="topic")
        except ContentNode.DoesNotExist:
            return KPIWithTrends.objects.none()

        contentnode_ct = ContentType.objects.get_for_model(ContentNode)
        # Business rule: Topic detail pages only have sections, and section's parent must be the topic
        placement_ids = KPIWithTrendsPlacement.objects.filter(
            content_type=contentnode_ct,
            object_id=place_id,
            topic__type="section",
            topic__parent_id=topic_node.id,
        ).values_list("kpi_with_trends_id", flat=True)
        return queryset.filter(id__in=placement_ids)

    def filter_by_place_id(
        self: "KPIWithTrendsFilter",
        queryset: QuerySet[KPIWithTrends],
        name: str,
        value: str,
    ) -> QuerySet[KPIWithTrends]:
        """Filter by place_id (MainPage, Governorate, or Topic ContentNode ID).

        This works in conjunction with filter_by_place.
        If place=main, filters by MainPage ID.
        If place=gov, filters by Governorate ID.
        If place=topic, filters by Topic ContentNode ID.
        """
        if not value:
            return queryset

        place = self.request.query_params.get("place", "").lower()

        if place == "main":
            return self._filter_by_main_place_id(queryset, value)
        elif place == "gov":
            return self._filter_by_gov_place_id(queryset, value)
        elif place == "topic":
            return self._filter_by_topic_place_id(queryset, value)

        # If place is not specified, we can't determine which model to use
        return queryset

    def _filter_by_main_place_id(
        self: "KPIWithTrendsFilter",
        queryset: QuerySet[KPIWithTrends],
        place_id: str,
    ) -> QuerySet[KPIWithTrends]:
        """Filter by MainPage ID."""
        mainpage_ct = ContentType.objects.get_for_model(MainPage)
        try:
            MainPage.objects.get(id=place_id)
        except MainPage.DoesNotExist:
            return KPIWithTrends.objects.none()

        # Business rule: Main Page only has topics
        placement_ids = KPIWithTrendsPlacement.objects.filter(
            content_type=mainpage_ct,
            object_id=place_id,
            topic__type="topic",
        ).values_list("kpi_with_trends_id", flat=True)
        return queryset.filter(id__in=placement_ids)

    def _filter_by_gov_place_id(
        self: "KPIWithTrendsFilter",
        queryset: QuerySet[KPIWithTrends],
        place_id: str,
    ) -> QuerySet[KPIWithTrends]:
        """Filter by Governorate ID."""
        gov_ct = ContentType.objects.get_for_model(Governorate)
        try:
            Governorate.objects.get(id=place_id)
        except Governorate.DoesNotExist:
            return KPIWithTrends.objects.none()

        # Business rule: Governorate only has topics
        placement_ids = KPIWithTrendsPlacement.objects.filter(
            content_type=gov_ct,
            object_id=place_id,
            topic__type="topic",
        ).values_list("kpi_with_trends_id", flat=True)
        return queryset.filter(id__in=placement_ids)

    def _filter_by_topic_place_id(
        self: "KPIWithTrendsFilter",
        queryset: QuerySet[KPIWithTrends],
        place_id: str,
    ) -> QuerySet[KPIWithTrends]:
        """Filter by Topic ContentNode ID."""
        contentnode_ct = ContentType.objects.get_for_model(ContentNode)
        try:
            topic_node = ContentNode.objects.get(id=place_id, type="topic")
        except ContentNode.DoesNotExist:
            return KPIWithTrends.objects.none()

        # Business rule: Topic detail pages only have sections, and section's parent must be the topic
        placement_ids = KPIWithTrendsPlacement.objects.filter(
            content_type=contentnode_ct,
            object_id=place_id,
            topic__type="section",
            topic__parent_id=topic_node.id,
        ).values_list("kpi_with_trends_id", flat=True)
        return queryset.filter(id__in=placement_ids)

    def filter_by_topic(
        self: "KPIWithTrendsFilter",
        queryset: QuerySet[KPIWithTrends],
        name: str,
        value: str,
    ) -> QuerySet[KPIWithTrends]:
        """Filter KPI With Trends by topic or section ID.

        Business rules enforced:
        - If place="main" or "gov": only accepts topics (type="topic")
        - If place="topic": only accepts sections (type="section") where parent is the topic
        """
        if not value:
            return queryset

        # Get place type from request to enforce business rules
        place = self.request.query_params.get("place", "").lower()
        place_id = self.request.query_params.get("place_id")

        # Verify content node exists and is a topic or section
        try:
            content_node = ContentNode.objects.get(
                id=value,
                type__in=["topic", "section"],
            )
        except ContentNode.DoesNotExist:
            return KPIWithTrends.objects.none()

        # Enforce business rules based on place type
        if place in ["main", "gov"]:
            # Business rule: Main Page and Governorate can only have topics
            if content_node.type != "topic":
                return KPIWithTrends.objects.none()

        elif place == "topic":
            # Business rule: Topic detail pages can only have sections
            if content_node.type != "section":
                return KPIWithTrends.objects.none()

            # Business rule: Section's parent must be the topic (place_id)
            if place_id and content_node.parent_id != place_id:
                return KPIWithTrends.objects.none()

        # Filter KPIWithTrends that have placements with this topic/section
        placement_ids = KPIWithTrendsPlacement.objects.filter(
            topic=content_node,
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


class KPIWithTrendsAdminFilter(KPIWithTrendsFilter):
    """Admin-only filters for KPI With Trends list endpoint.

    Extends KPIWithTrendsFilter with additional admin-only filters:
    - workflow_status: Filter by workflow status (published, draft, submitted, under_review, rejected)
    """

    workflow_status = django_filters.ChoiceFilter(
        method="filter_by_workflow_status",
        choices=[
            ("published", "Published"),
            ("draft", "Draft"),
            ("submitted", "Submitted"),
            ("under_review", "Under Review"),
            ("rejected", "Rejected"),
        ],
    )

    class Meta:
        """Meta options."""

        model = KPIWithTrends
        fields = [
            "place",
            "place_id",
            "topic_id",
            "search",
            "workflow_status",
        ]

    def filter_by_workflow_status(
        self: "KPIWithTrendsAdminFilter",
        queryset: QuerySet[KPIWithTrends],
        name: str,
        value: str,
    ) -> QuerySet[KPIWithTrends]:
        """Filter KPI With Trends by workflow status (from KPI With Trends perspective).

        Supported values:
        - 'published': KPI With Trends with completed workflow (status=completed)
        - 'draft': KPI With Trends not submitted yet OR returned to submitter (workflow status=draft)
        - 'submitted': KPI With Trends that have been submitted but not yet claimed (workflow status=submitted)
        - 'under_review': KPI With Trends with active or paused workflow (status=active or paused)
        - 'rejected': KPI With Trends with cancelled workflow (status=cancelled)
        """
        return filter_queryset_by_workflow_status(KPIWithTrends, queryset, value)


class GovernorateKPIAdminFilter(django_filters.FilterSet):
    """Admin-only filters for Governorate KPI list endpoint.

    Extends GovernorateKPIFilter with additional admin-only filters:
    - workflow_status: Filter by workflow status (published, draft, submitted, under_review, rejected)
    """

    code = django_filters.CharFilter(
        field_name="governorate__code",
        lookup_expr="exact",
    )

    class Meta:
        """Meta options."""

        model = GovernorateKPI
        fields = ["governorate_id", "code"]


class GovernorateKPIFilter(django_filters.FilterSet):
    """Filters for Governorate KPI list endpoint.

    Supported query params:
    - code: string (exact match) - Filter by governorate code (e.g., "JO-AM")
    """

    code = django_filters.CharFilter(
        field_name="governorate__code",
        lookup_expr="exact",
    )

    class Meta:
        """Meta options."""

        model = GovernorateKPI
        fields = ["code", "governorate_id"]
