"""Admin configuration for help center."""

from django.contrib import admin

from cms.help_center.models import HelpCenter


@admin.register(HelpCenter)
class HelpCenterAdmin(admin.ModelAdmin):
    """Admin interface for HelpCenter."""

    list_display = [
        "id",
        "name_ar",
        "name_en",
        "created_at",
        "updated_at",
    ]
    list_filter = [
        "created_at",
        "updated_at",
    ]
    search_fields = [
        "name_ar",
        "name_en",
        "description_ar",
        "description_en",
    ]
    readonly_fields = [
        "id",
        "created_at",
        "updated_at",
    ]
    fields = [
        "id",
        "name_ar",
        "name_en",
        "description_ar",
        "description_en",
        "media_file",
        "created_at",
        "updated_at",
    ]
