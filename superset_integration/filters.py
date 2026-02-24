"""FilterSets for superset_integration app."""

import django_filters
from django.contrib.contenttypes.models import ContentType
from django.db.models import QuerySet

from content.models import ContentNode
from workflow.utils import filter_queryset_by_workflow_status

from .models import Dashboard, Dataset


class DatasetAdminFilter(django_filters.FilterSet):
    """Admin-only filters for Dataset list endpoint.

    Supported query params:
    - workflow_status: string (published, draft, submitted, under_review, rejected)
    - parent_id: string (ContentNode ID) - Filter by the ContentNode (folder) the dataset is linked to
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
    has_node = django_filters.BooleanFilter(method="filter_has_node")
    parent_id = django_filters.CharFilter(field_name="node__id", lookup_expr="exact")
    shared_with_user_id = django_filters.CharFilter(
        method="filter_shared_with_user_id",
    )

    class Meta:
        """Meta options."""

        model = Dataset
        fields = ["workflow_status", "has_node", "parent_id", "shared_with_user_id"]

    def filter_by_workflow_status(
        self: "DatasetAdminFilter",
        queryset: QuerySet[Dataset],
        name: str,
        value: str,
    ) -> QuerySet[Dataset]:
        """Filter datasets by workflow status."""
        del name
        return filter_queryset_by_workflow_status(Dataset, queryset, value)

    def filter_has_node(
        self: "DatasetAdminFilter",
        queryset: QuerySet[Dataset],
        name: str,
        value: bool,
    ) -> QuerySet[Dataset]:
        """Filter by whether dataset is node-linked."""
        del name
        if value:
            return queryset.filter(node__isnull=False)
        return queryset.filter(node__isnull=True)

    def filter_shared_with_user_id(
        self: "DatasetAdminFilter",
        queryset: QuerySet[Dataset],
        name: str,
        value: str,
    ) -> QuerySet[Dataset]:
        """Filter by shared user id for private datasets."""
        del name
        if not value:
            return queryset
        return queryset.filter(shared_with_users__id=value)


class DatasetPublicFilter(django_filters.FilterSet):
    """Public filters for Dataset list endpoint.

    Supported query params:
    - node: string (ContentNode ID) - Filter by the ContentNode (folder) the dataset is linked to
    - user: string (User ID) - Filter by the user who created the dataset
    """

    node = django_filters.CharFilter(field_name="node__id", lookup_expr="exact")
    user = django_filters.CharFilter(field_name="created_by__id", lookup_expr="exact")

    class Meta:
        """Meta options."""

        model = Dataset
        fields = ["node", "user"]


class DashboardPublicFilter(django_filters.FilterSet):
    """Public filters for Dashboard list endpoint.

    Supported query params:
    - node: string (section ContentNode ID) - Filter by dashboard section
    - user: string (User ID) - Filter by the user who created the dashboard
    """

    node = django_filters.CharFilter(method="filter_by_node")
    user = django_filters.CharFilter(field_name="created_by__id", lookup_expr="exact")

    class Meta:
        """Meta options."""

        model = Dashboard
        fields = ["node", "user"]

    def filter_by_node(
        self: "DashboardPublicFilter",
        queryset: QuerySet[Dashboard],
        name: str,
        value: str,
    ) -> QuerySet[Dashboard]:
        """Filter dashboards by section ContentNode ID."""
        del name
        if not value:
            return queryset

        contentnode_ct = ContentType.objects.get_for_model(ContentNode)
        return queryset.filter(
            content_type=contentnode_ct,
            object_id=value,
        )


class DashboardAdminFilter(django_filters.FilterSet):
    """Admin-only filters for Dashboard list endpoint.

    Supported query params:
    - section_id: string (optional) - Filter by section ContentNode ID
    - workflow_status: string (published, draft, submitted, under_review, rejected)
    """

    section_id = django_filters.CharFilter(method="filter_by_section_id")
    shared_with_user_id = django_filters.CharFilter(
        method="filter_shared_with_user_id",
    )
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

        model = Dashboard
        fields = ["section_id", "workflow_status", "shared_with_user_id"]

    def filter_by_workflow_status(
        self: "DashboardAdminFilter",
        queryset: QuerySet[Dashboard],
        name: str,
        value: str,
    ) -> QuerySet[Dashboard]:
        """Filter dashboards by workflow status."""
        del name
        return filter_queryset_by_workflow_status(Dashboard, queryset, value)

    def filter_by_section_id(
        self: "DashboardAdminFilter",
        queryset: QuerySet[Dashboard],
        name: str,
        value: str,
    ) -> QuerySet[Dashboard]:
        """Filter Dashboards by section ContentNode ID."""
        if not value:
            return queryset

        # Get ContentNode by id and verify it's a section
        try:
            content_node = ContentNode.objects.get(id=value)
            if content_node.type != "section":
                return Dashboard.objects.none()
        except ContentNode.DoesNotExist:
            return Dashboard.objects.none()

        # Get ContentNode content type
        contentnode_ct = ContentType.objects.get_for_model(ContentNode)
        # Filter Dashboards that belong to this section
        return queryset.filter(
            content_type=contentnode_ct,
            object_id=value,
        )

    def filter_shared_with_user_id(
        self: "DashboardAdminFilter",
        queryset: QuerySet[Dashboard],
        name: str,
        value: str,
    ) -> QuerySet[Dashboard]:
        """Filter by shared user id for dashboards."""
        del name
        if not value:
            return queryset
        return queryset.filter(shared_with_users__id=value)
