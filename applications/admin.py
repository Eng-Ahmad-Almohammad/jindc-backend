"""Admin configuration for the applications app."""

from django.contrib import admin

from applications.models import ResearcherApplication


@admin.register(ResearcherApplication)
class ResearcherApplicationAdmin(admin.ModelAdmin):
    """Admin interface for ResearcherApplication."""

    list_display = [
        "application_number",
        "id",
        "user",
        "workflow_status_display",
        "terms_accepted",
        "created_at",
    ]
    list_filter = ["terms_accepted", "created_at"]
    search_fields = ["application_number", "user__email", "reason"]
    readonly_fields = [
        "application_number",
        "workflow_status_display",
        "created_at",
        "updated_at",
    ]

    def workflow_status_display(
        self: "ResearcherApplicationAdmin",
        obj: ResearcherApplication,
    ) -> str:
        """Display workflow status."""
        status = obj.workflow_status
        return status or "No workflow"

    workflow_status_display.short_description = "Status"
