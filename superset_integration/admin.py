"""Admin configuration for superset_integration app models."""

from django.contrib import admin

from .models import KPI, Dataset, SupersetConfig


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


@admin.register(KPI)
class KPIAdmin(admin.ModelAdmin):
    """Admin interface for KPI."""

    list_display = [
        "name_en",
        "identifier",
        "node",
        "arrow_color",
        "created_at",
    ]
    list_filter = ["arrow_color", "created_at"]
    search_fields = [
        "name_en",
        "name_ar",
        "identifier",
        "arrow_color",
        "node__name_en",
        "node__name_ar",
    ]
    list_select_related = ["node"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": ["id", "identifier", "node"],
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
                "fields": ["superset_metric"],
            },
        ),
        (
            "Arrow Indicator Settings",
            {
                "fields": ["has_arrow", "arrow_up_color", "arrow_down_color"],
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
