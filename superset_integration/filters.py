"""FilterSets for superset_integration app."""

import django_filters
from django.contrib.contenttypes.models import ContentType
from django.db.models import QuerySet

from content.models import ContentNode

from .models import Dashboard, Dataset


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


class DashboardFilter(django_filters.FilterSet):
    """Filters for Dashboard list endpoint.

    Supported query params:
    - section_id: string (optional) - Filter by section ContentNode ID
    - is_published: boolean (optional) - Filter by published status
    """

    section_id = django_filters.CharFilter(method="filter_by_section_id")
    is_published = django_filters.BooleanFilter(field_name="is_published")

    class Meta:
        """Meta options."""

        model = Dashboard
        fields = ["section_id", "is_published"]

    def filter_by_section_id(
        self: "DashboardFilter",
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
