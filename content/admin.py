"""Admin configuration for content app models."""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import (
    ContentNode,
    District,
    Governorate,
    MainPage,
    Region,
    SectionMetadata,
    TableMetadata,
    TableMetadataRelatedConcept,
    TopicMetadata,
)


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
            _("Basic Information"),
            {
                "fields": [
                    "id",
                    "type",
                    "parent",
                ],
            },
        ),
        (
            _("English Content"),
            {
                "fields": ["name_en", "description_en"],
            },
        ),
        (
            _("Arabic Content"),
            {
                "fields": ["name_ar", "description_ar"],
            },
        ),
        (
            _("Metadata"),
            {
                "fields": ["metadata"],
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


@admin.register(TopicMetadata)
class TopicMetadataAdmin(admin.ModelAdmin):
    """Admin interface for TopicMetadata."""

    list_display = ["node", "icon", "created_at"]
    list_filter = ["created_at"]
    search_fields = ["node__name_en", "node__name_ar"]
    list_select_related = ["node"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            _("Basic Information"),
            {
                "fields": ["id", "node"],
            },
        ),
        (
            _("Metadata"),
            {
                "fields": ["icon"],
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


@admin.register(SectionMetadata)
class SectionMetadataAdmin(admin.ModelAdmin):
    """Admin interface for SectionMetadata."""

    list_display = ["node", "section_role", "icon", "created_at"]
    list_filter = ["section_role", "created_at"]
    search_fields = [
        "node__name_en",
        "node__name_ar",
    ]
    list_select_related = ["node"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            _("Basic Information"),
            {
                "fields": ["id", "node"],
            },
        ),
        (
            _("Metadata"),
            {
                "fields": ["section_role", "icon"],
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


class TableMetadataRelatedConceptInline(admin.TabularInline):
    """Related concepts (term/definition) for table metadata."""

    model = TableMetadataRelatedConcept
    extra = 0
    fields = [
        "sort_order",
        "term_ar",
        "definition_ar",
        "term_en",
        "definition_en",
    ]
    ordering = ["sort_order", "id"]


@admin.register(TableMetadata)
class TableMetadataAdmin(admin.ModelAdmin):
    """Admin interface for folder-linked table metadata."""

    list_display = ["table_name_en", "table_name_ar", "folder", "id", "created_at"]
    search_fields = [
        "table_name_en",
        "table_name_ar",
        "subject_name_en",
        "subject_name_ar",
        "folder__name_en",
        "folder__name_ar",
    ]
    list_select_related = ["folder"]
    autocomplete_fields = ["folder"]
    readonly_fields = ["id", "created_at", "updated_at"]
    inlines = [TableMetadataRelatedConceptInline]


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    """Admin interface for Region."""

    list_display = ["name_en", "name_ar", "created_at", "updated_at"]
    list_filter = ["created_at"]
    search_fields = ["name_en", "name_ar", "description_en", "description_ar"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            _("Basic Information"),
            {
                "fields": ["id"],
            },
        ),
        (
            _("English Content"),
            {
                "fields": ["name_en", "description_en"],
            },
        ),
        (
            _("Arabic Content"),
            {
                "fields": ["name_ar", "description_ar"],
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
            _("Basic Information"),
            {
                "fields": ["id", "code", "region", "area"],
            },
        ),
        (
            _("Population Information"),
            {
                "fields": [
                    "number_of_population_in_end_of_year",
                    "growth_rate_of_population",
                ],
            },
        ),
        (
            _("English Content"),
            {
                "fields": ["name_en", "description_en"],
            },
        ),
        (
            _("Arabic Content"),
            {
                "fields": ["name_ar", "description_ar"],
            },
        ),
        (
            _("Relationships"),
            {
                "fields": ["nearest_governorate"],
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
