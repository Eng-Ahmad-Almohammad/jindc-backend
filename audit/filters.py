"""Filters for the audit log read API."""

from __future__ import annotations

import django_filters
from django.db.models import Q, QuerySet
from django.utils.translation import gettext_lazy as _

from audit.models import AuditLog, AuditModuleChoices


class AuditLogFilter(django_filters.FilterSet):
    """Filtering for audit log list endpoint."""

    module = django_filters.ChoiceFilter(
        field_name="module",
        choices=AuditModuleChoices.choices,
        label=_("Module"),
    )
    action = django_filters.CharFilter(
        field_name="action",
        lookup_expr="icontains",
        label=_("Action"),
    )
    result = django_filters.CharFilter(
        field_name="result",
        lookup_expr="iexact",
        label=_("Result"),
    )
    actor_id = django_filters.CharFilter(
        field_name="actor_id",
        lookup_expr="exact",
        label=_("Actor ID"),
    )
    object_id = django_filters.CharFilter(
        field_name="object_id",
        lookup_expr="exact",
        label=_("Object ID"),
    )
    content_type_id = django_filters.NumberFilter(
        field_name="content_type_id",
        label=_("Content Type ID"),
    )
    timestamp_after = django_filters.DateTimeFilter(
        field_name="timestamp",
        lookup_expr="gte",
        label=_("Timestamp After"),
    )
    timestamp_before = django_filters.DateTimeFilter(
        field_name="timestamp",
        lookup_expr="lte",
        label=_("Timestamp Before"),
    )
    search = django_filters.CharFilter(
        method="filter_search",
        label=_("Search"),
    )

    class Meta:
        """Meta options."""

        model = AuditLog
        fields = [
            "module",
            "action",
            "result",
            "actor_id",
            "object_id",
            "content_type_id",
            "timestamp_after",
            "timestamp_before",
            "search",
        ]

    def filter_search(
        self: "AuditLogFilter",
        queryset: QuerySet[AuditLog],
        name: str,
        value: str,
    ) -> QuerySet[AuditLog]:
        """Search by actor full name or source IP address."""
        if not value:
            return queryset
        return queryset.filter(
            Q(actor__full_name__icontains=value) | Q(source_ip__icontains=value),
        )
