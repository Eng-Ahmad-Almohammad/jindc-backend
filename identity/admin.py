"""Django admin configuration for identity app."""

from typing import Any, Optional

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.http import HttpRequest
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from identity.models import IdentityProviderAccount, Permission, PublicCapability, Role, RolePermission, User, UserRole


class IdentityProviderAccountInline(admin.TabularInline):
    """Inline admin for IdentityProviderAccount."""

    model = IdentityProviderAccount
    extra = 0
    fields = (
        "provider",
        "external_user_id",
        "allows_citizen_context",
        "allows_employee_context",
        "is_active",
        "created_at",
    )
    readonly_fields = ("created_at",)
    verbose_name = _("Identity Account")
    verbose_name_plural = _("Identity Accounts")


class PublicCapabilityInline(admin.TabularInline):
    """Inline admin for PublicCapability."""

    model = PublicCapability
    extra = 0
    fields = ("capability_code", "verified", "created_at")
    readonly_fields = ("created_at",)
    verbose_name = _("Public Capability")
    verbose_name_plural = _("Public Capabilities")
    can_delete = False  # Prevent deletion from user admin (workflow-managed)


class UserRoleInline(admin.TabularInline):
    """Inline admin for UserRole."""

    model = UserRole
    extra = 0
    fields = ("role", "created_at")
    readonly_fields = ("created_at",)
    verbose_name = _("User Role")
    verbose_name_plural = _("User Roles")

    def formfield_for_foreignkey(
        self: "UserRoleInline",
        db_field: Any,
        request: HttpRequest,
        **kwargs: Any,
    ) -> Any:
        """Customize queryset for role field."""
        if db_field.name == "role":
            # Show only active roles, ordered by name
            kwargs["queryset"] = Role.objects.filter(is_active=True).order_by("name")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Admin interface for User model.

    Django superadmin can create and manage users here.
    """

    # List display
    list_display = (
        "email",
        "full_name",
        "phone_number",
        "identity_number",
        "is_active",
        "is_staff",
        "identity_count",
        "roles_display",
        "created_at",
    )
    list_filter = (
        "is_active",
        "is_staff",
        "is_superuser",
        "created_at",
    )
    search_fields = (
        "email",
        "full_name",
        "phone_number",
        "identity_number",
    )
    ordering = ("-created_at",)

    # Form fieldsets
    fieldsets = (
        (
            _("Identity Information"),
            {
                "fields": (
                    "email",
                    "full_name",
                    "phone_number",
                    "identity_number",
                ),
            },
        ),
        (
            _("Status & Permissions"),
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                ),
            },
        ),
        (
            _("Authentication"),
            {
                "fields": ("password",),
                "description": _(
                    "Password is hashed. Use 'Change password' form to update.",
                ),
            },
        ),
        (
            _("Important dates"),
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "full_name",
                    "password1",
                    "password2",
                    "is_staff",
                    "is_active",
                ),
            },
        ),
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    # Inlines
    inlines = [
        IdentityProviderAccountInline,
        UserRoleInline,
        PublicCapabilityInline,
    ]

    def identity_count(self: "UserAdmin", obj: User) -> str:
        """Display count of identity accounts."""
        count = obj.identity_accounts.count()
        if count == 0:
            return format_html(
                '<span style="color: #999;">%s</span>',
                _("No identities"),
            )
        return str(count)

    identity_count.short_description = _("Identities")

    def roles_display(self: "UserAdmin", obj: User) -> str:
        """Display user roles."""
        roles = obj.user_roles.select_related("role").all()
        if not roles:
            return format_html('<span style="color: #999;">%s</span>', _("No roles"))
        role_names = [role.role.name for role in roles]
        return ", ".join(role_names)

    roles_display.short_description = _("Roles")


@admin.register(IdentityProviderAccount)
class IdentityProviderAccountAdmin(admin.ModelAdmin):
    """Admin interface for IdentityProviderAccount."""

    list_display = (
        "user",
        "provider",
        "external_user_id",
        "allows_citizen_context",
        "allows_employee_context",
        "is_active",
        "created_at",
    )
    list_filter = (
        "provider",
        "allows_citizen_context",
        "allows_employee_context",
        "is_active",
        "created_at",
    )
    search_fields = (
        "user__email",
        "user__full_name",
        "external_user_id",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
    )
    fieldsets = (
        (
            _("User & Provider"),
            {
                "fields": (
                    "user",
                    "provider",
                    "external_user_id",
                ),
            },
        ),
        (
            _("Context Eligibility"),
            {
                "fields": (
                    "allows_citizen_context",
                    "allows_employee_context",
                ),
                "description": _(
                    "Determines which access context this identity provides. "
                    "Employee context takes priority if both are enabled.",
                ),
            },
        ),
        (
            _("Status"),
            {
                "fields": ("is_active",),
            },
        ),
        (
            _("Metadata"),
            {
                "fields": ("metadata",),
                "classes": ("collapse",),
            },
        ),
        (
            _("Important dates"),
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    def formfield_for_foreignkey(
        self: "IdentityProviderAccountAdmin",
        db_field: Any,
        request: HttpRequest,
        **kwargs: Any,
    ) -> Any:
        """Customize queryset for user field."""
        if db_field.name == "user":
            # Show all active users, ordered by name
            kwargs["queryset"] = User.objects.filter(is_active=True).order_by(
                "full_name",
                "email",
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    """Admin interface for Role model."""

    list_display = (
        "name",
        "name_ar",
        "description",
        "is_protected",
        "is_active",
        "permission_count",
        "user_count",
        "created_at",
    )
    list_filter = (
        "is_protected",
        "is_liaison_officer",
        "is_active",
        "created_at",
    )
    search_fields = (
        "name",
        "name_ar",
        "description",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
    )
    fieldsets = (
        (
            _("Role Information"),
            {
                "fields": (
                    "name",
                    "name_ar",
                    "description",
                ),
            },
        ),
        (
            _("Status"),
            {
                "fields": (
                    "is_protected",
                    "is_liaison_officer",
                    "is_active",
                ),
                "description": _(
                    "Protected roles cannot be deleted. "
                    "Inactive roles are hidden from assignment.",
                ),
            },
        ),
        (
            _("Important dates"),
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    def permission_count(self: "RoleAdmin", obj: Role) -> int:
        """Display count of permissions."""
        return obj.role_permissions.count()

    permission_count.short_description = _("Permissions")

    def user_count(self: "RoleAdmin", obj: Role) -> int:
        """Display count of users with this role."""
        return obj.role_users.count()

    user_count.short_description = _("Users")

    def has_delete_permission(
        self: "RoleAdmin",
        request: HttpRequest,
        obj: Optional[Role] = None,
    ) -> bool:
        """Prevent deletion of protected roles."""
        if obj and obj.is_protected:
            return False
        return super().has_delete_permission(request, obj)


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    """Admin interface for Permission model.

    Permissions are defined in code and cannot be created or deleted via admin.
    Only descriptions can be edited.
    """

    list_display = (
        "code",
        "description_en",
        "description_ar",
        "group_name_en",
        "group_name_ar",
        "role_count",
        "created_at",
    )
    list_filter = ("created_at",)
    search_fields = (
        "code",
        "description_en",
        "description_ar",
        "group_name_en",
        "group_name_ar",
    )
    readonly_fields = (
        "code",
        "created_at",
        "updated_at",
    )
    fieldsets = (
        (
            _("Permission Information"),
            {
                "fields": (
                    "code",
                    "description_en",
                    "description_ar",
                    "group_name_en",
                    "group_name_ar",
                ),
                "description": _(
                    "⚠️ Permissions are defined in code and cannot be created "
                    "or deleted via admin. Only descriptions can be edited.",
                ),
            },
        ),
        (
            _("Important dates"),
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    def role_count(self: "PermissionAdmin", obj: Permission) -> int:
        """Display count of roles with this permission."""
        return obj.permission_roles.count()

    role_count.short_description = _("Roles")

    def has_add_permission(self: "PermissionAdmin", request: HttpRequest) -> bool:
        """Prevent creating permissions via admin."""
        return False

    def has_delete_permission(
        self: "PermissionAdmin",
        request: HttpRequest,
        obj: Optional[Permission] = None,
    ) -> bool:
        """Prevent deleting permissions via admin."""
        return False


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    """Admin interface for UserRole model."""

    list_display = (
        "user",
        "role",
        "created_at",
    )
    list_filter = (
        "role",
        "created_at",
    )
    search_fields = (
        "user__email",
        "user__full_name",
        "role__name",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
    )
    fieldsets = (
        (
            _("Assignment"),
            {
                "fields": (
                    "user",
                    "role",
                ),
            },
        ),
        (
            _("Important dates"),
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    def formfield_for_foreignkey(
        self: "UserRoleAdmin",
        db_field: Any,
        request: HttpRequest,
        **kwargs: Any,
    ) -> Any:
        """Customize queryset for foreign key fields."""
        if db_field.name == "user":
            # Show all active users, ordered by name
            kwargs["queryset"] = User.objects.filter(is_active=True).order_by(
                "full_name",
                "email",
            )
        elif db_field.name == "role":
            # Show only active roles, ordered by name
            kwargs["queryset"] = Role.objects.filter(is_active=True).order_by("name")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(RolePermission)
class RolePermissionAdmin(admin.ModelAdmin):
    """Admin interface for RolePermission model."""

    list_display = (
        "role",
        "permission",
        "created_at",
    )
    list_filter = (
        "role",
        "permission",
        "created_at",
    )
    search_fields = (
        "role__name",
        "permission__code",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
    )
    fieldsets = (
        (
            _("Assignment"),
            {
                "fields": (
                    "role",
                    "permission",
                ),
            },
        ),
        (
            _("Important dates"),
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    def formfield_for_foreignkey(
        self: "RolePermissionAdmin",
        db_field: Any,
        request: HttpRequest,
        **kwargs: Any,
    ) -> Any:
        """Customize queryset for foreign key fields."""
        if db_field.name == "role":
            # Show only active roles, ordered by name
            kwargs["queryset"] = Role.objects.filter(is_active=True).order_by("name")
        elif db_field.name == "permission":
            # Show all permissions, ordered by code
            kwargs["queryset"] = Permission.objects.all().order_by("code")
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


@admin.register(PublicCapability)
class PublicCapabilityAdmin(admin.ModelAdmin):
    """Admin interface for PublicCapability.

    Note: This should be read-only or workflow-managed only.
    Super Admin should not arbitrarily grant citizen capabilities.
    """

    list_display = (
        "user",
        "capability_code",
        "verified",
        "created_at",
    )
    list_filter = (
        "capability_code",
        "verified",
        "created_at",
    )
    search_fields = (
        "user__email",
        "user__full_name",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
    )
    fieldsets = (
        (
            _("Capability Assignment"),
            {
                "fields": (
                    "user",
                    "capability_code",
                    "verified",
                ),
                "description": _(
                    "⚠️ WARNING: Citizen capabilities should be granted via "
                    "workflows and business rules, not arbitrarily by admins. "
                    "This interface is for viewing and verification status only.",
                ),
            },
        ),
        (
            _("Important dates"),
            {
                "fields": (
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    def has_add_permission(self: "PublicCapabilityAdmin", request: HttpRequest) -> bool:
        """Optionally prevent adding capabilities via admin."""
        # Uncomment to prevent admin from adding capabilities:
        return super().has_add_permission(request)

    def has_delete_permission(
        self: "PublicCapabilityAdmin",
        request: HttpRequest,
        obj: Optional[PublicCapability] = None,
    ) -> bool:
        """Optionally prevent deleting capabilities via admin."""
        # Uncomment to prevent admin from deleting capabilities:
        return super().has_delete_permission(request, obj)

    def formfield_for_foreignkey(
        self: "PublicCapabilityAdmin",
        db_field: Any,
        request: HttpRequest,
        **kwargs: Any,
    ) -> Any:
        """Customize queryset for user field."""
        if db_field.name == "user":
            # Show all active users, ordered by name
            kwargs["queryset"] = User.objects.filter(is_active=True).order_by(
                "full_name",
                "email",
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)
