"""Admin configuration for superset_integration app models."""

from django.contrib import admin

from .models import KPI, Dataset, DatasetConfiguration, KPIPlacement, SupersetConfig


@admin.register(SupersetConfig)
class SupersetConfigAdmin(admin.ModelAdmin):
    """Admin interface for SupersetConfig."""

    list_display = ["name", "base_url", "username", "is_active", "created_at"]
    list_filter = ["is_active", "created_at"]
    search_fields = ["name", "base_url", "username"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": ["id", "name", "is_active"],
            },
        ),
        (
            "Connection Details",
            {
                "fields": ["base_url", "username", "password"],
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


@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    """Admin interface for Dataset."""

    list_display = [
        "name_en",
        "superset_dataset_id",
        "node",
        "is_published",
        "created_at",
    ]
    list_filter = ["is_published", "created_at"]
    search_fields = [
        "name_en",
        "name_ar",
        "superset_dataset_id",
        "node__name_en",
        "node__name_ar",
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
            "Dataset Details",
            {
                "fields": ["superset_dataset_id", "is_published", "selected_columns"],
            },
        ),
        (
            "Names",
            {
                "fields": ["name_en", "name_ar"],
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


@admin.register(DatasetConfiguration)
class DatasetConfigurationAdmin(admin.ModelAdmin):
    """Admin interface for DatasetConfiguration."""

    list_display = [
        "id",
        "dataset",
        "columns_count",
        "created_at",
    ]
    list_filter = ["created_at"]
    search_fields = [
        "dataset__name_en",
        "dataset__name_ar",
        "dataset__superset_dataset_id",
    ]
    list_select_related = ["dataset"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": ["id", "dataset"],
            },
        ),
        (
            "Configuration",
            {
                "fields": ["columns"],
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

    def columns_count(
        self: "DatasetConfigurationAdmin",
        obj: DatasetConfiguration,
    ) -> int:
        """Return the number of columns in this configuration."""
        if isinstance(obj.columns, list):
            return len(obj.columns)
        return 0

    columns_count.short_description = "Columns Count"


class KPIPlacementInline(admin.TabularInline):
    """Inline admin for KPI Placements within KPI."""

    model = KPIPlacement
    extra = 0
    readonly_fields = ["id", "content_type", "object_id", "entity_display"]
    show_change_link = True

    def entity_display(self: "KPIPlacementInline", obj: KPIPlacement) -> str:
        """Display entity information in a readable format."""
        if obj.entity:
            return str(obj.entity)
        return f"{obj.content_type} - {obj.object_id}"

    entity_display.short_description = "Entity"


@admin.register(KPI)
class KPIAdmin(admin.ModelAdmin):
    """Admin interface for KPI."""

    list_display = [
        "name_en",
        "superset_dataset_id",
        "icon",
        "has_arrow",
        "last_value",
        "created_at",
    ]
    list_filter = ["has_arrow", "created_at"]
    search_fields = [
        "name_en",
        "name_ar",
        "superset_dataset_id",
        "description_en",
        "description_ar",
        "last_value",
        "icon",
    ]
    readonly_fields = ["id", "created_at", "updated_at"]
    inlines = [KPIPlacementInline]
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
            "Superset Integration",
            {
                "fields": ["superset_dataset_id"],
            },
        ),
        (
            "Display Settings",
            {
                "fields": ["icon", "has_arrow", "last_value"],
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


@admin.register(KPIPlacement)
class KPIPlacementAdmin(admin.ModelAdmin):
    """Admin interface for KPIPlacement."""

    list_display = [
        "id",
        "kpi",
        "content_type",
        "object_id",
        "entity_display",
        "created_at",
    ]
    list_filter = ["content_type", "created_at"]
    search_fields = [
        "kpi__name_en",
        "kpi__name_ar",
        "kpi__superset_dataset_id",
        "object_id",
    ]
    list_select_related = ["kpi", "content_type"]
    readonly_fields = ["id", "created_at", "updated_at", "entity_display"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": ["id", "kpi"],
            },
        ),
        (
            "Entity Information",
            {
                "fields": ["content_type", "object_id", "entity_display"],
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

    def entity_display(self: "KPIPlacementAdmin", obj: KPIPlacement) -> str:
        """Display entity information in a readable format."""
        if obj.entity:
            entity_str = str(obj.entity)
            # Add entity type for better context
            return f"{obj.content_type.model}: {entity_str}"
        return f"{obj.content_type} - {obj.object_id}"

    entity_display.short_description = "Entity"
