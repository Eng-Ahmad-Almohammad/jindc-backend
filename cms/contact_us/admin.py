"""Admin configuration for contact_us app models."""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import ContactUs


@admin.register(ContactUs)
class ContactUsAdmin(admin.ModelAdmin):
    """Admin interface for ContactUs singleton model."""

    list_display = [
        "id",
        "email",
        "phone_number",
        "address_en",
        "working_days_en",
        "working_hours",
        "created_at",
        "updated_at",
    ]
    list_filter = ["created_at", "updated_at"]
    search_fields = [
        "email",
        "phone_number",
        "address_en",
        "address_ar",
        "working_days_en",
        "working_days_ar",
        "working_hours",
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
            _("Contact Information"),
            {
                "fields": [
                    "phone_number",
                    "email",
                ],
            },
        ),
        (
            _("Address Information"),
            {
                "fields": [
                    "address_en",
                    "address_ar",
                ],
            },
        ),
        (
            _("Working Hours"),
            {
                "fields": [
                    "working_days_en",
                    "working_days_ar",
                    "working_hours",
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
        self: "ContactUsAdmin",
        request: object,
    ) -> bool:
        """Prevent adding more than one record (singleton pattern)."""
        if ContactUs.objects.exists():
            return False
        return super().has_add_permission(request)

    def has_delete_permission(
        self: "ContactUsAdmin",
        request: object,
        obj: ContactUs | None = None,
    ) -> bool:
        """Allow deletion but warn that it's a singleton."""
        return super().has_delete_permission(request, obj)
