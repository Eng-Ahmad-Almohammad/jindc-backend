"""Admin configuration for superset_integration app models."""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import Dataset, DatasetConfiguration, SupersetConfig


@admin.register(SupersetConfig)
class SupersetConfigAdmin(admin.ModelAdmin):
    """Admin interface for SupersetConfig."""

    list_display = ["name", "base_url", "username", "is_active", "created_at"]
    list_filter = ["is_active", "created_at"]
    search_fields = ["name", "base_url", "username"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            _("Basic Information"),
            {
                "fields": ["id", "name", "is_active"],
            },
        ),
        (
            _("Connection Details"),
            {
                "fields": ["base_url", "username", "password"],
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


@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    """Admin interface for Dataset."""

    list_display = [
        "name_en",
        "superset_dataset_id",
        "node",
        "version_number",
        "is_archived",
        "created_at",
    ]
    list_filter = ["is_archived", "created_at"]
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
            _("Basic Information"),
            {
                "fields": ["id", "node"],
            },
        ),
        (
            _("Dataset Details"),
            {
                "fields": [
                    "superset_dataset_id",
                    "version_number",
                    "is_archived",
                    "previous_version",
                    "created_by",
                    "selected_columns",
                ],
            },
        ),
        (
            _("Names"),
            {
                "fields": ["name_en", "name_ar"],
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
            _("Basic Information"),
            {
                "fields": ["id", "dataset"],
            },
        ),
        (
            _("Configuration"),
            {
                "fields": ["columns"],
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

    def columns_count(
        self: "DatasetConfigurationAdmin",
        obj: DatasetConfiguration,
    ) -> int:
        """Return the number of columns in this configuration."""
        if isinstance(obj.columns, list):
            return len(obj.columns)
        return 0

    columns_count.short_description = _("Columns Count")
