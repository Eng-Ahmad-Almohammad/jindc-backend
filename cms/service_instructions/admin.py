"""Admin configuration for service instructions."""

from django.contrib import admin

from cms.service_instructions.models import ServiceInstruction


@admin.register(ServiceInstruction)
class ServiceInstructionAdmin(admin.ModelAdmin):
    """Admin interface for ServiceInstruction."""

    list_display = [
        "id",
        "service",
        "text_ar",
        "text_en",
        "created_at",
        "updated_at",
    ]
    list_filter = [
        "service",
        "created_at",
        "updated_at",
    ]
    search_fields = [
        "text_ar",
        "text_en",
    ]
    readonly_fields = [
        "id",
        "created_at",
        "updated_at",
    ]
    fields = [
        "id",
        "service",
        "text_ar",
        "text_en",
        "created_at",
        "updated_at",
    ]
