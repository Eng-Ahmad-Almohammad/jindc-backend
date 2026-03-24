"""FilterSets for identity app models."""

import django_filters
from django.db.models import Q, QuerySet

from identity.models import Permission, Role, User


class RoleFilter(django_filters.FilterSet):
    """Filters for Role list endpoint.

    Supported query params:
    - is_active: boolean (optional) - Filter by active status
    - is_protected: boolean (optional) - Filter by protected status
    - search: string (optional) - Search in name or name_ar (icontains)
    """

    is_active = django_filters.BooleanFilter(field_name="is_active")
    is_protected = django_filters.BooleanFilter(field_name="is_protected")
    search = django_filters.CharFilter(method="filter_search")

    class Meta:
        """Meta options."""

        model = Role
        fields = ["is_active", "is_protected", "search"]

    def filter_search(
        self: "RoleFilter",
        queryset: QuerySet[Role],
        name: str,
        value: str,
    ) -> QuerySet[Role]:
        """Search in role English or Arabic name using icontains."""
        if not value:
            return queryset

        search_term = value.strip()
        if not search_term:
            return queryset

        return queryset.filter(
            Q(name__icontains=search_term) | Q(name_ar__icontains=search_term),
        )


class PermissionFilter(django_filters.FilterSet):
    """Filters for Permission list endpoint.

    Supported query params:
    - app: string (optional) - Filter by app name
    - model: string (optional) - Filter by model name (requires app)
    - action: string (optional) - Filter by action type
    - search: string (optional) - Search in code, description_en, description_ar, group_name_en, group_name_ar
    """

    app = django_filters.CharFilter(method="filter_app")
    model = django_filters.CharFilter(method="filter_model")
    action = django_filters.CharFilter(method="filter_action")
    search = django_filters.CharFilter(method="filter_search")

    class Meta:
        """Meta options."""

        model = Permission
        fields = ["app", "model", "action", "search"]

    def filter_app(
        self: "PermissionFilter",
        queryset: QuerySet[Permission],
        name: str,
        value: str,
    ) -> QuerySet[Permission]:
        """Filter by app name."""
        if not value:
            return queryset
        return queryset.filter(code__startswith=f"{value}.")

    def filter_model(
        self: "PermissionFilter",
        queryset: QuerySet[Permission],
        name: str,
        value: str,
    ) -> QuerySet[Permission]:
        """Filter by model name (requires app to be set)."""
        if not value:
            return queryset
        app = self.data.get("app")
        if app:
            return queryset.filter(code__startswith=f"{app}.{value}.")
        return queryset

    def filter_action(
        self: "PermissionFilter",
        queryset: QuerySet[Permission],
        name: str,
        value: str,
    ) -> QuerySet[Permission]:
        """Filter by action type."""
        if not value:
            return queryset
        return queryset.filter(code__contains=f".{value}_")

    def filter_search(
        self: "PermissionFilter",
        queryset: QuerySet[Permission],
        name: str,
        value: str,
    ) -> QuerySet[Permission]:
        """Search in code, description_en, description_ar, group_name_en, and group_name_ar."""
        if not value:
            return queryset

        search_term = value.strip()
        if not search_term:
            return queryset

        return queryset.filter(
            Q(code__icontains=search_term)
            | Q(description_en__icontains=search_term)
            | Q(description_ar__icontains=search_term)
            | Q(group_name_en__icontains=search_term)
            | Q(group_name_ar__icontains=search_term),
        )


class UserFilter(django_filters.FilterSet):
    """Filters for User list endpoint.

    Supported query params:
    - is_active: boolean (optional) - Filter by active status
    - role: string (ULID, optional) - Filter by role ID (exact match)
    - permission: string (ULID, optional) - Filter by permission ID (exact match)
    - search: string (optional) - Search in email, full_name, phone_number
    """

    is_active = django_filters.BooleanFilter(field_name="is_active")
    role = django_filters.CharFilter(field_name="user_roles__role_id", distinct=True)
    permission = django_filters.CharFilter(
        field_name="user_roles__role__role_permissions__permission_id",
        distinct=True,
    )
    search = django_filters.CharFilter(method="filter_search")

    class Meta:
        """Meta options."""

        model = User
        fields = ["is_active", "role", "permission", "search"]

    def filter_search(
        self: "UserFilter",
        queryset: QuerySet[User],
        name: str,
        value: str,
    ) -> QuerySet[User]:
        """Search in email, full_name, and phone_number."""
        if not value:
            return queryset

        search_term = value.strip()
        if not search_term:
            return queryset

        return queryset.filter(
            Q(email__icontains=search_term)
            | Q(full_name__icontains=search_term)
            | Q(phone_number__icontains=search_term),
        )
