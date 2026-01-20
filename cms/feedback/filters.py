"""FilterSets for CMS app."""

import django_filters
from django.db.models import Q, QuerySet

from cms.feedback.models import Feedback, FeedbackStatus


class FeedbackFilter(django_filters.FilterSet):
    """Filters for Feedback admin list endpoint.

    Supported query params:
    - status: string (optional) - Filter by status: 'open' or 'closed'
    - category: string (optional) - Filter by category ID (ULID)
    - search: string (optional) - Search in name, email, subject, feedback, reference_number
    - created_after: datetime (optional) - Filter feedback created after this date
    - created_before: datetime (optional) - Filter feedback created before this date
    """

    status = django_filters.ChoiceFilter(
        choices=FeedbackStatus.choices,
        field_name="status",
        lookup_expr="exact",
    )
    category = django_filters.CharFilter(field_name="category_id")
    search = django_filters.CharFilter(method="filter_search")
    created_after = django_filters.DateTimeFilter(
        field_name="created_at",
        lookup_expr="gte",
    )
    created_before = django_filters.DateTimeFilter(
        field_name="created_at",
        lookup_expr="lte",
    )

    class Meta:
        """Meta options."""

        model = Feedback
        fields = [
            "status",
            "category",
            "search",
            "created_after",
            "created_before",
        ]

    def filter_search(
        self: "FeedbackFilter",
        queryset: QuerySet[Feedback],
        name: str,
        value: str,
    ) -> QuerySet[Feedback]:
        """Search in name, email, subject, feedback, and reference_number."""
        if not value:
            return queryset

        search_term = value.strip()
        if not search_term:
            return queryset

        return queryset.filter(
            Q(name__icontains=search_term)
            | Q(email__icontains=search_term)
            | Q(reference_number__icontains=search_term)  # noqa: C812
        )
