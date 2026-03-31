"""Admin configuration for the applications app."""

from django.contrib import admin

from applications.models import (
    ExternalEntityExcelApplication,
    ExternalEntityExcelFilledFile,
    ExternalEntityExcelTemplateFile,
    RequestDataApplication,
    RequestDataApplicationOutput,
    RequestDataApplicationOutputAttachment,
    ResearcherApplication,
)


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


class OutputAttachmentInline(admin.TabularInline):
    """Inline admin for output attachments."""

    model = RequestDataApplicationOutputAttachment
    extra = 0
    readonly_fields = ["created_at"]


@admin.register(RequestDataApplicationOutput)
class RequestDataApplicationOutputAdmin(admin.ModelAdmin):
    """Admin interface for RequestDataApplicationOutput."""

    list_display = ["application", "created_at"]
    readonly_fields = ["created_at", "updated_at"]
    inlines = [OutputAttachmentInline]


@admin.register(RequestDataApplication)
class RequestDataApplicationAdmin(admin.ModelAdmin):
    """Admin interface for RequestDataApplication."""

    list_display = [
        "application_number",
        "id",
        "user",
        "reason",
        "directorate",
        "department",
        "workflow_status_display",
        "terms_accepted",
        "created_at",
    ]
    list_filter = ["terms_accepted", "reason", "created_at"]
    search_fields = ["application_number", "user__email", "details"]
    readonly_fields = [
        "application_number",
        "workflow_status_display",
        "created_at",
        "updated_at",
    ]

    def workflow_status_display(
        self: "RequestDataApplicationAdmin",
        obj: RequestDataApplication,
    ) -> str:
        """Display workflow status."""
        status = obj.workflow_status
        return status or "No workflow"

    workflow_status_display.short_description = "Status"


class ExternalEntityExcelTemplateInline(admin.TabularInline):
    """Inline for original template files."""

    model = ExternalEntityExcelTemplateFile
    extra = 0
    readonly_fields = ["created_at"]


class ExternalEntityExcelFilledInline(admin.TabularInline):
    """Inline for liaison-filled files."""

    model = ExternalEntityExcelFilledFile
    extra = 0
    readonly_fields = ["created_at"]


@admin.register(ExternalEntityExcelApplication)
class ExternalEntityExcelApplicationAdmin(admin.ModelAdmin):
    """Admin for external-entity Excel workflow applications."""

    list_display = [
        "application_number",
        "id",
        "user",
        "directorate",
        "liaison_officer_role",
        "workflow_status_display",
        "created_at",
    ]
    list_filter = ["created_at"]
    search_fields = ["application_number", "user__email", "note"]
    readonly_fields = [
        "application_number",
        "workflow_status_display",
        "created_at",
        "updated_at",
    ]
    inlines = [ExternalEntityExcelTemplateInline, ExternalEntityExcelFilledInline]

    def workflow_status_display(
        self: "ExternalEntityExcelApplicationAdmin",
        obj: ExternalEntityExcelApplication,
    ) -> str:
        """Display workflow status."""
        status = obj.workflow_status
        return status or "No workflow"

    workflow_status_display.short_description = "Status"
