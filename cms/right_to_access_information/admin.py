"""Admin configuration for right_to_access_information app models."""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import RightToAccessInformation


@admin.register(RightToAccessInformation)
class RightToAccessInformationAdmin(admin.ModelAdmin):
    """Admin interface for RightToAccessInformation singleton model."""

    list_display = [
        "id",
        "url",
        "created_at",
        "updated_at",
    ]
    list_filter = ["created_at", "updated_at"]
    search_fields = [
        "url",
    ]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            _("Basic Information"),
            {
                "fields": ["id"],
            },
        ),
        (
            _("URL Information"),
            {
                "fields": [
                    "url",
                ],
            },
        ),
        (
            _("Timestamps"),
            {
                "fields": ["created_at", "updated_at"],
                "classes": ["collapse"],
            },
        ),
    ]

    def has_add_permission(
        self: "RightToAccessInformationAdmin",
        request: object,
    ) -> bool:
        """Prevent adding more than one record (singleton pattern)."""
        if RightToAccessInformation.objects.exists():
            return False
        return super().has_add_permission(request)

    def has_delete_permission(
        self: "RightToAccessInformationAdmin",
        request: object,
        obj: RightToAccessInformation | None = None,
    ) -> bool:
        """Allow deletion but warn that it's a singleton."""
        return super().has_delete_permission(request, obj)
