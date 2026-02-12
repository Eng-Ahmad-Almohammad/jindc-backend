"""Admin configuration for workflow app."""

from django.contrib import admin

from workflow.models import Action, ContentWorkflowMapping, Step, Workflow


@admin.register(Workflow)
class WorkflowAdmin(admin.ModelAdmin):
    """Admin interface for Workflow model."""

    list_display = ["name_en", "name_ar", "active", "version", "created_at"]
    list_filter = ["active", "version"]
    search_fields = ["name_en", "name_ar"]
    readonly_fields = ["id", "created_at", "updated_at"]


@admin.register(Step)
class StepAdmin(admin.ModelAdmin):
    """Admin interface for Step model."""

    list_display = [
        "name_en",
        "name_ar",
        "workflow",
        "is_initial",
        "role",
        "x_position",
        "y_position",
    ]
    list_filter = ["workflow", "is_initial", "role"]
    search_fields = ["name_en", "name_ar"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = (
        (
            "Basic Information",
            {
                "fields": (
                    "workflow",
                    "name_ar",
                    "name_en",
                    "is_initial",
                    "role",
                ),
            },
        ),
        (
            "Position",
            {
                "fields": (
                    "x_position",
                    "y_position",
                ),
                "description": "Position coordinates for frontend visualization",
            },
        ),
        (
            "Metadata",
            {
                "fields": (
                    "id",
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )


@admin.register(Action)
class ActionAdmin(admin.ModelAdmin):
    """Admin interface for Action model."""

    list_display = [
        "name_en",
        "name_ar",
        "step",
        "next_step",
        "action_type",
        "status",
    ]
    list_filter = ["action_type", "status", "step"]
    search_fields = ["name_en", "name_ar"]
    readonly_fields = ["id", "created_at", "updated_at"]


@admin.register(ContentWorkflowMapping)
class ContentWorkflowMappingAdmin(admin.ModelAdmin):
    """Admin interface for ContentWorkflowMapping model."""

    list_display = [
        "content_type",
        "workflow",
        "created_at",
    ]
    list_filter = ["workflow"]
    search_fields = [
        "content_type",
        "workflow__name_en",
        "workflow__name_ar",
    ]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = (
        (
            "Mapping Configuration",
            {
                "fields": (
                    "content_type",
                    "workflow",
                ),
            },
        ),
        (
            "Metadata",
            {
                "fields": (
                    "id",
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )
