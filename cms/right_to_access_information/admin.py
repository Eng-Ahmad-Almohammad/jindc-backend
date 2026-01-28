"""Admin configuration for right_to_access_information app models."""

from django.contrib import admin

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
            "Basic Information",
            {
                "fields": ["id"],
            },
        ),
        (
            "URL Information",
            {
                "fields": [
                    "url",
                ],
            },
        ),
        (
            "Timestamps",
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
