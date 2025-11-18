"""Admin configuration for content app models."""

from django.contrib import admin

from .models import CalendarEvent, ContentNode, SectionMetadata, TopicMetadata


@admin.register(ContentNode)
class ContentNodeAdmin(admin.ModelAdmin):
    """Admin interface for ContentNode."""

    list_display = ["name_en", "type", "parent", "created_at", "updated_at"]
    list_filter = ["type", "created_at"]
    search_fields = ["name_en", "name_ar", "description_en", "description_ar"]
    list_select_related = ["parent"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": [
                    "id",
                    "type",
                    "parent",
                ],
            },
        ),
        (
            "English Content",
            {
                "fields": ["name_en", "description_en"],
            },
        ),
        (
            "Arabic Content",
            {
                "fields": ["name_ar", "description_ar"],
            },
        ),
        (
            "Metadata",
            {
                "fields": ["metadata"],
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


@admin.register(TopicMetadata)
class TopicMetadataAdmin(admin.ModelAdmin):
    """Admin interface for TopicMetadata."""

    list_display = ["node", "icon", "logo", "banner", "created_at"]
    list_filter = ["created_at"]
    search_fields = ["node__name_en", "node__name_ar"]
    list_select_related = ["node"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": ["id", "node"],
            },
        ),
        (
            "Quality Standards",
            {
                "fields": ["icon", "logo", "banner", "quality_standards_file"],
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


@admin.register(SectionMetadata)
class SectionMetadataAdmin(admin.ModelAdmin):
    """Admin interface for SectionMetadata."""

    list_display = ["node", "created_at"]
    list_filter = ["created_at"]
    search_fields = [
        "node__name_en",
        "node__name_ar",
        "methodology_en",
        "methodology_ar",
    ]
    list_select_related = ["node"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": ["id", "node"],
            },
        ),
        (
            "Methodology (English)",
            {
                "fields": ["methodology_en"],
            },
        ),
        (
            "Methodology (Arabic)",
            {
                "fields": ["methodology_ar"],
            },
        ),
        (
            "Files",
            {
                "fields": ["metadata_file"],
                "description": "Upload PDF, CSV, or Excel file (max 50MB)",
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


@admin.register(CalendarEvent)
class CalendarEventAdmin(admin.ModelAdmin):
    """Admin interface for CalendarEvent."""

    list_display = ["name_en", "date", "node", "created_at"]
    list_filter = ["date", "created_at"]
    search_fields = ["name_en", "name_ar", "description_en", "description_ar"]
    list_select_related = ["node"]
    readonly_fields = ["id", "created_at", "updated_at"]
    date_hierarchy = "date"
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": ["id", "date", "node"],
            },
        ),
        (
            "English Content",
            {
                "fields": ["name_en", "description_en"],
            },
        ),
        (
            "Arabic Content",
            {
                "fields": ["name_ar", "description_ar"],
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
