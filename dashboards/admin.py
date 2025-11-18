"""Admin configuration for the dashboards app."""

from django.contrib import admin

from .models import PublishedDashboard, SupersetGuestToken


@admin.register(SupersetGuestToken)
class SupersetGuestTokenAdmin(admin.ModelAdmin):
    """Admin configuration for SupersetGuestToken model."""

    list_display = [
        "dashboard",
        "user_id",
        "expires_at",
        "is_used",
        "created_at",
    ]
    list_filter = ["is_used", "expires_at", "created_at"]
    search_fields = ["dashboard__name", "user_id"]
    readonly_fields = ["token", "created_at", "updated_at"]
    list_editable = ["is_used"]

    fieldsets = (
        (
            "Token Information",
            {"fields": ("dashboard", "user_id", "token", "expires_at")},
        ),
        ("Status", {"fields": ("is_used",)}),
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
        "created_at",
        "updated_at",
    ]
    list_filter = ["created_at", "updated_at"]
    search_fields = ["title", "superset_id", "embed_uuid"]
    readonly_fields = ["created_at", "updated_at"]

    fieldsets = (
        (
            "Dashboard Information",
            {"fields": ("title", "superset_id", "embed_uuid", "url", "thumbnail_url")},
        ),
        (
            "Metadata",
            {"fields": ("created_at", "updated_at"), "classes": ("collapse",)},
        ),
    )
