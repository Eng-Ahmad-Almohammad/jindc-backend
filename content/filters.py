"""FilterSets for content app models."""

import django_filters
from django.db.models import Q, QuerySet

from workflow.utils import filter_queryset_by_workflow_status

from .models import ContentNode, Governorate, SectionRole, TableMetadata


class GovernorateFilter(django_filters.FilterSet):
    """Filters for Governorate list endpoint.

    Supported query params:
    - code: string (exact match) - Filter by governorate code (e.g., "JO-AM")
    """

    code = django_filters.CharFilter(field_name="code", lookup_expr="exact")

    class Meta:
        """Meta options."""

        model = Governorate
        fields = ["code"]


class ContentNodeAdminFilter(django_filters.FilterSet):
    """Admin filters for ContentNode endpoints."""

    search = django_filters.CharFilter(method="filter_search")
    section_role = django_filters.ChoiceFilter(
        field_name="section_meta__section_role",
        choices=SectionRole.choices,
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
    type = django_filters.ChoiceFilter(
        field_name="type",
        choices=ContentNode.TYPE_CHOICES,
    )

    class Meta:
        """Meta options."""

        model = ContentNode
        fields = [
            "search",
            "workflow_status",
            "type",
            "parent_id",
            "section_role",
        ]

    def filter_search(
        self: "ContentNodeAdminFilter",
        queryset: QuerySet[ContentNode],
        name: str,
        value: str,
    ) -> QuerySet[ContentNode]:
        """Filter by search term across multilingual name/description."""
        if not value:
            return queryset
        return queryset.filter(
            Q(name_en__icontains=value)
            | Q(name_ar__icontains=value)
            | Q(description_en__icontains=value)
            | Q(description_ar__icontains=value),
        )

    def filter_by_workflow_status(
        self: "ContentNodeAdminFilter",
        queryset: QuerySet[ContentNode],
        name: str,
        value: str,
    ) -> QuerySet[ContentNode]:
        """Filter ContentNodes by workflow status."""
        return filter_queryset_by_workflow_status(ContentNode, queryset, value)


class SectionListFilter(django_filters.FilterSet):
    """Query params for public section listings under a topic.

    - section_role: exact match on `SectionMetadata.section_role` (e.g. ministry_planning_indicators)
    """

    section_role = django_filters.ChoiceFilter(
        field_name="section_meta__section_role",
        choices=SectionRole.choices,
    )

    class Meta:
        """Meta options."""

        model = ContentNode
        fields = ["section_role"]


class TableMetadataFilter(django_filters.FilterSet):
    """Filters for table metadata list endpoints.

    - folder: exact folder ContentNode id (OneToOne)
    - search: icontains on a few prominent text fields
    """

    folder = django_filters.CharFilter(field_name="folder_id", lookup_expr="exact")
    search = django_filters.CharFilter(method="filter_search")

    class Meta:
        """Meta options."""

        model = TableMetadata
        fields = ["folder"]

    def filter_search(
        self: "TableMetadataFilter",
        queryset: QuerySet,
        name: str,
        value: str,
    ) -> QuerySet:
        """Filter by search term across key labels."""
        if not value:
            return queryset
        return queryset.filter(
            Q(table_name_en__icontains=value)
            | Q(table_name_ar__icontains=value)
            | Q(subject_name_en__icontains=value)
            | Q(subject_name_ar__icontains=value),
        ).distinct()
