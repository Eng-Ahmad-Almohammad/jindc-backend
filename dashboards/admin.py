"""Admin configuration for the dashboards app."""

from django.contrib import admin

from .models import PublishedDashboard, SupersetConfiguration, SupersetGuestToken


@admin.register(SupersetConfiguration)
class SupersetConfigurationAdmin(admin.ModelAdmin):
    """Admin configuration for SupersetConfiguration model."""

    list_display = ["name", "superset_url", "is_active", "created_at", "updated_at"]
    list_filter = ["is_active", "created_at", "updated_at"]
    search_fields = ["name", "superset_url"]
    readonly_fields = ["created_at", "updated_at"]
    list_editable = ["is_active"]

    fieldsets = (
        ("Configuration", {"fields": ("name", "superset_url", "is_active")}),
        ("Credentials", {"fields": ("superset_username", "superset_password")}),
        (
            "Metadata",
            {"fields": ("created_at", "updated_at"), "classes": ("collapse",)},
        ),
    )


@admin.register(SupersetGuestToken)
class SupersetGuestTokenAdmin(admin.ModelAdmin):
    """Admin configuration for SupersetGuestToken model."""

    list_display = [
        "dashboard",
        "user_id",
        "expires_at",
        "is_used",
        "is_active",
        "created_at",
    ]
    list_filter = ["is_used", "is_active", "expires_at", "created_at"]
    search_fields = ["dashboard__name", "user_id"]
    readonly_fields = ["token", "created_at", "updated_at"]
    list_editable = ["is_used"]

    fieldsets = (
        (
            "Token Information",
            {"fields": ("dashboard", "user_id", "token", "expires_at")},
        ),
        ("Status", {"fields": ("is_used", "is_active")}),
        (
            "Metadata",
            {"fields": ("created_at", "updated_at"), "classes": ("collapse",)},
        ),
    )


@admin.register(PublishedDashboard)
class PublishedDashboardAdmin(admin.ModelAdmin):
    """Admin configuration for PublishedDashboard model."""

    list_display = [
        "title",
        "superset_id",
        "embed_uuid",
        "is_active",
        "created_at",
        "updated_at",
    ]
    list_filter = ["is_active", "created_at", "updated_at"]
    search_fields = ["title", "superset_id", "embed_uuid"]
    readonly_fields = ["created_at", "updated_at"]
    list_editable = ["is_active"]

    fieldsets = (
        (
            "Dashboard Information",
            {"fields": ("title", "superset_id", "embed_uuid", "url", "thumbnail_url")},
        ),
        ("Status", {"fields": ("is_active",)}),
        (
            "Metadata",
            {"fields": ("created_at", "updated_at"), "classes": ("collapse",)},
        ),
    )
