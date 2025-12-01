"""Admin configuration for content app models."""

from django.contrib import admin

from .models import CalendarEvent, ContentNode, District, Governorate, MainPage, Region, SectionMetadata, TopicMetadata


@admin.register(ContentNode)
class ContentNodeAdmin(admin.ModelAdmin):
    """Admin interface for ContentNode."""

    list_display = ["name_en", "id", "type", "parent", "created_at", "updated_at"]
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


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    """Admin interface for Region."""

    list_display = ["name_en", "name_ar", "created_at", "updated_at"]
    list_filter = ["created_at"]
    search_fields = ["name_en", "name_ar", "description_en", "description_ar"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": ["id"],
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


class DistrictInline(admin.TabularInline):
    """Inline admin for Districts within Governorate."""

    model = District
    extra = 0
    fields = ["name_en", "name_ar"]
    readonly_fields = ["id"]
    show_change_link = True


@admin.register(Governorate)
class GovernorateAdmin(admin.ModelAdmin):
    """Admin interface for Governorate."""

    list_display = [
        "name_en",
        "id",
        "code",
        "region",
        "area",
        "number_of_population_in_end_of_year",
        "growth_rate_of_population",
        "created_at",
    ]
    list_filter = ["region", "created_at"]
    search_fields = ["name_en", "name_ar", "code", "description_en", "description_ar"]
    list_select_related = ["region"]
    readonly_fields = ["id", "created_at", "updated_at"]
    filter_horizontal = ["nearest_governorate"]
    inlines = [DistrictInline]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": ["id", "code", "region", "area"],
            },
        ),
        (
            "Population Information",
            {
                "fields": [
                    "number_of_population_in_end_of_year",
                    "growth_rate_of_population",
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
            "Relationships",
            {
                "fields": ["nearest_governorate"],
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


@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    """Admin interface for District."""

    list_display = ["name_en", "governorate", "created_at"]
    list_filter = ["governorate__region", "governorate", "created_at"]
    search_fields = ["name_en", "name_ar", "description_en", "description_ar"]
    list_select_related = ["governorate", "governorate__region"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": ["id", "governorate"],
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


@admin.register(MainPage)
class MainPageAdmin(admin.ModelAdmin):
    """Admin interface for MainPage."""

    list_display = ["id", "created_at", "updated_at"]
    list_filter = ["created_at"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": ["id"],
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
