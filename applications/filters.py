"""Filters for the applications app."""

import django_filters
from django.contrib.contenttypes.models import ContentType
from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from applications.models import Department, Directorate, RequestDataApplication, ResearcherApplication
from workflow.models import WorkflowExecutionStatusChoices, WorkflowInstance


class ServiceApplicationFilter(django_filters.FilterSet):
    """Generic filter for service applications.

    Supports filtering by status, application_number, date ranges, and search.
    Designed to be reusable across different service application types.
    """

    status = django_filters.ChoiceFilter(
        method="filter_by_workflow_status",
        choices=WorkflowExecutionStatusChoices.choices,
        label=_("Status"),
        help_text=_("Filter by application workflow status"),
    )
    application_number = django_filters.CharFilter(
        field_name="application_number",
        lookup_expr="icontains",
        label=_("Application Number"),
        help_text=_("Filter by application number (partial match)"),
    )
    created_after = django_filters.DateTimeFilter(
        field_name="created_at",
        lookup_expr="gte",
        label=_("Created After"),
        help_text=_("Filter applications created on or after this date"),
    )
    created_before = django_filters.DateTimeFilter(
        field_name="created_at",
        lookup_expr="lte",
        label=_("Created Before"),
        help_text=_("Filter applications created on or before this date"),
    )
    search = django_filters.CharFilter(
        method="filter_search",
        label=_("Search"),
        help_text=_("Search in reason text and application number"),
    )

    def filter_by_workflow_status(
        self: "ServiceApplicationFilter",
        queryset: "django_filters.QuerySet",
        name: str,
        value: str,
    ) -> "django_filters.QuerySet":
        """Filter by workflow status."""
        if not value:
            return queryset
        content_type = ContentType.objects.get_for_model(ResearcherApplication)
        workflow_instance_ids = WorkflowInstance.objects.filter(
            content_type=content_type,
            status=value,
        ).values_list("object_id", flat=True)
        return queryset.filter(id__in=workflow_instance_ids)

    def filter_search(
        self: "ServiceApplicationFilter",
        queryset: "django_filters.QuerySet",
        name: str,
        value: str,
    ) -> "django_filters.QuerySet":
        """Search in reason text and application number."""
        if not value:
            return queryset
        return queryset.filter(
            Q(reason__icontains=value) | Q(application_number__icontains=value),
        )

    class Meta:
        """Meta options."""

        model = ResearcherApplication
        fields = [
            "status",
            "application_number",
            "created_after",
            "created_before",
            "search",
        ]


class RequestDataApplicationFilter(django_filters.FilterSet):
    """Filter for request data applications.

    Supports filtering by status, application_number, date ranges, and search.
    """

    status = django_filters.ChoiceFilter(
        method="filter_by_workflow_status",
        choices=WorkflowExecutionStatusChoices.choices,
        label=_("Status"),
        help_text=_("Filter by application workflow status"),
    )
    application_number = django_filters.CharFilter(
        field_name="application_number",
        lookup_expr="icontains",
        label=_("Application Number"),
        help_text=_("Filter by application number (partial match)"),
    )
    created_after = django_filters.DateTimeFilter(
        field_name="created_at",
        lookup_expr="gte",
        label=_("Created After"),
    )
    created_before = django_filters.DateTimeFilter(
        field_name="created_at",
        lookup_expr="lte",
        label=_("Created Before"),
    )
    search = django_filters.CharFilter(
        method="filter_search",
        label=_("Search"),
        help_text=_("Search in details and application number"),
    )

    def filter_by_workflow_status(
        self: "RequestDataApplicationFilter",
        queryset: "django_filters.QuerySet",
        name: str,
        value: str,
    ) -> "django_filters.QuerySet":
        """Filter by workflow status."""
        if not value:
            return queryset
        content_type = ContentType.objects.get_for_model(RequestDataApplication)
        workflow_instance_ids = WorkflowInstance.objects.filter(
            content_type=content_type,
            status=value,
        ).values_list("object_id", flat=True)
        return queryset.filter(id__in=workflow_instance_ids)

    def filter_search(
        self: "RequestDataApplicationFilter",
        queryset: "django_filters.QuerySet",
        name: str,
        value: str,
    ) -> "django_filters.QuerySet":
        """Search in details and application number."""
        if not value:
            return queryset
        return queryset.filter(
            Q(details__icontains=value) | Q(application_number__icontains=value),
        )

    class Meta:
        """Meta options."""

        model = RequestDataApplication
        fields = [
            "status",
            "application_number",
            "created_after",
            "created_before",
            "search",
        ]


class DirectorateFilter(django_filters.FilterSet):
    """Filter for admin directorate list. Filter by is_active, search by name."""

    is_active = django_filters.BooleanFilter(
        label=_("Active"),
        help_text=_("Filter by active status (true/false)"),
    )
    search = django_filters.CharFilter(
        method="filter_search",
        label=_("Search"),
        help_text=_("Search in name (English and Arabic)"),
    )

    def filter_search(
        self: "DirectorateFilter",
        queryset: "django_filters.QuerySet",
        name: str,
        value: str,
    ) -> "django_filters.QuerySet":
        """Search in name_en and name_ar."""
        if not value or not value.strip():
            return queryset
        return queryset.filter(
            Q(name_en__icontains=value) | Q(name_ar__icontains=value),
        )

    class Meta:
        """Meta options."""

        model = Directorate
        fields = ["is_active", "search"]


class DepartmentFilter(django_filters.FilterSet):
    """Filter for public department list. Filter by directorate."""

    directorate = django_filters.CharFilter(
        field_name="directorate_id",
        label=_("Directorate"),
        help_text=_("Filter departments by directorate ID (ULID)"),
    )

    class Meta:
        """Meta options."""

        model = Department
        fields = ["directorate"]


class DepartmentAdminFilter(django_filters.FilterSet):
    """Filter for admin department list. Filter by directorate, is_active, search by name."""

    directorate = django_filters.CharFilter(
        field_name="directorate_id",
        label=_("Directorate"),
        help_text=_("Filter departments by directorate ID (ULID)"),
    )
    is_active = django_filters.BooleanFilter(
        label=_("Active"),
        help_text=_("Filter by active status (true/false)"),
    )
    search = django_filters.CharFilter(
        method="filter_search",
        label=_("Search"),
        help_text=_("Search in name (English and Arabic)"),
    )

    def filter_search(
        self: "DepartmentAdminFilter",
        queryset: "django_filters.QuerySet",
        name: str,
        value: str,
    ) -> "django_filters.QuerySet":
        """Search in name_en and name_ar."""
        if not value or not value.strip():
            return queryset
        return queryset.filter(
            Q(name_en__icontains=value) | Q(name_ar__icontains=value),
        )

    class Meta:
        """Meta options."""

        model = Department
        fields = ["directorate", "is_active", "search"]
