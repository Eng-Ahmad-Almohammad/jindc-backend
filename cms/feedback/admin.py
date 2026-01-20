"""CMS admin."""

from django.contrib import admin
from django.db.models import QuerySet
from django.utils.translation import gettext_lazy as _
from rest_framework.request import Request

from cms.feedback.models import Feedback, FeedbackCategory


@admin.register(FeedbackCategory)
class FeedbackCategoryAdmin(admin.ModelAdmin):
    """Admin configuration for FeedbackCategory."""

    list_display = ["name_en", "name_ar", "created_at"]
    search_fields = ["name_en", "name_ar"]
    list_filter = ["created_at"]


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    """Admin configuration for Feedback."""

    list_display = [
        "reference_number",
        "subject",
        "name",
        "email",
        "category",
        "status",
        "employee",
        "has_reply",
        "created_at",
    ]
    list_filter = ["status", "category", "created_at", "replied_at"]
    search_fields = [
        "reference_number",
        "subject",
        "name",
        "email",
        "feedback",
    ]
    readonly_fields = ["reference_number", "created_at", "updated_at", "replied_at"]
    fieldsets = (
        (
            _("Reference Information"),
            {
                "fields": ("reference_number", "status"),
            },
        ),
        (
            _("Submitter Information"),
            {
                "fields": ("name", "email"),
            },
        ),
        (
            _("Feedback Details"),
            {
                "fields": ("category", "subject", "feedback"),
            },
        ),
        (
            _("Reply Information"),
            {
                "fields": ("employee", "reply", "replied_at"),
            },
        ),
        (
            _("Timestamps"),
            {
                "fields": ("created_at", "updated_at"),
            },
        ),
    )

    def has_reply(self: "FeedbackAdmin", obj: Feedback) -> bool:
        """Check if feedback has a reply."""
        return bool(obj.reply)

    has_reply.boolean = True
    has_reply.short_description = _("Has Reply")

    def get_queryset(self: "FeedbackAdmin", request: Request) -> QuerySet:
        """Optimize queryset with select_related."""
        queryset = super().get_queryset(request)
        return queryset.select_related("category", "employee")
