"""Admin configuration for kpi app models."""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import KPI, KPIPlacement, KPIRefreshJob, KPIRefreshJobLog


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

    entity_display.short_description = _("Entity")


@admin.register(KPI)
class KPIAdmin(admin.ModelAdmin):
    """Admin interface for KPI."""

    list_display = [
        "name_en",
        "superset_chart_id",
        "refresh_period",
        "current_year",
        "current_quarter",
        "icon",
        "current_value",
        "last_snapshot_date",
        "created_at",
    ]
    list_filter = ["refresh_period", "current_year", "current_quarter", "created_at"]
    search_fields = [
        "name_en",
        "name_ar",
        "superset_chart_id",
        "description_en",
        "description_ar",
        "unit_en",
        "unit_ar",
        "icon",
    ]
    readonly_fields = [
        "id",
        "created_at",
        "updated_at",
        "current_value",
        "previous_value",
        # Note: last_snapshot_date is editable for testing purposes
        # In production, it should only be updated by the refresh job
    ]
    inlines = [KPIPlacementInline]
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
                "fields": ["name_en", "description_en", "unit_en"],
            },
        ),
        (
            _("Arabic Content"),
            {
                "fields": ["name_ar", "description_ar", "unit_ar"],
            },
        ),
        (
            _("Superset Integration"),
            {
                "fields": ["superset_chart_id", "refresh_period"],
            },
        ),
        (
            _("Time Period"),
            {
                "fields": ["current_year", "current_quarter"],
            },
        ),
        (
            _("Display Settings"),
            {
                "fields": [
                    "icon",
                    "positive_change_color",
                    "negative_change_color",
                ],
            },
        ),
        (
            _("Snapshot Data"),
            {
                "fields": [
                    "current_value",
                    "previous_value",
                    "last_snapshot_date",
                ],
                "classes": ["collapse"],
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
        "kpi__superset_chart_id",
        "object_id",
    ]
    list_select_related = ["kpi", "content_type"]
    readonly_fields = ["id", "created_at", "updated_at", "entity_display"]
    fieldsets = [
        (
            _("Basic Information"),
            {
                "fields": ["id", "kpi"],
            },
        ),
        (
            _("Entity Information"),
            {
                "fields": ["content_type", "object_id", "entity_display"],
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

    def entity_display(self: "KPIPlacementAdmin", obj: KPIPlacement) -> str:
        """Display entity information in a readable format."""
        if obj.entity:
            entity_str = str(obj.entity)
            # Add entity type for better context
            return f"{obj.content_type.model}: {entity_str}"
        return f"{obj.content_type} - {obj.object_id}"

    entity_display.short_description = _("Entity")


class KPIRefreshJobLogInline(admin.TabularInline):
    """Inline admin for KPI Refresh Job Logs within Job."""

    model = KPIRefreshJobLog
    extra = 0
    readonly_fields = [
        "id",
        "kpi",
        "status",
        "previous_value",
        "new_value",
        "error_message",
        "processing_time_seconds",
        "created_at",
    ]
    can_delete = False
    show_change_link = True


@admin.register(KPIRefreshJob)
class KPIRefreshJobAdmin(admin.ModelAdmin):
    """Admin interface for KPI Refresh Job."""

    list_display = [
        "id",
        "status",
        "started_at",
        "completed_at",
        "total_kpis",
        "successful_kpis",
        "failed_kpis",
        "skipped_kpis",
        "execution_time_seconds",
    ]
    list_filter = ["status", "started_at"]
    search_fields = ["id", "error_message"]
    readonly_fields = [
        "id",
        "started_at",
        "completed_at",
        "total_kpis",
        "processed_kpis",
        "successful_kpis",
        "failed_kpis",
        "skipped_kpis",
        "execution_time_seconds",
        "created_at",
        "updated_at",
    ]
    inlines = [KPIRefreshJobLogInline]
    fieldsets = [
        (
            _("Job Information"),
            {
                "fields": ["id", "status", "started_at", "completed_at"],
            },
        ),
        (
            _("Statistics"),
            {
                "fields": [
                    "total_kpis",
                    "processed_kpis",
                    "successful_kpis",
                    "failed_kpis",
                    "skipped_kpis",
                    "execution_time_seconds",
                ],
            },
        ),
        (
            _("Error Information"),
            {
                "fields": ["error_message"],
                "classes": ["collapse"],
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


@admin.register(KPIRefreshJobLog)
class KPIRefreshJobLogAdmin(admin.ModelAdmin):
    """Admin interface for KPI Refresh Job Log."""

    list_display = [
        "id",
        "job",
        "kpi",
        "status",
        "previous_value",
        "new_value",
        "processing_time_seconds",
        "created_at",
    ]
    list_filter = ["status", "created_at", "job"]
    search_fields = [
        "kpi__name_en",
        "kpi__name_ar",
        "kpi__superset_chart_id",
        "error_message",
        "job__id",
    ]
    readonly_fields = [
        "id",
        "job",
        "kpi",
        "status",
        "previous_value",
        "new_value",
        "error_message",
        "processing_time_seconds",
        "created_at",
        "updated_at",
    ]
    list_select_related = ["job", "kpi"]
    fieldsets = [
        (
            _("Basic Information"),
            {
                "fields": ["id", "job", "kpi", "status"],
            },
        ),
        (
            _("Values"),
            {
                "fields": ["previous_value", "new_value"],
            },
        ),
        (
            _("Performance"),
            {
                "fields": ["processing_time_seconds"],
            },
        ),
        (
            _("Error Information"),
            {
                "fields": ["error_message"],
                "classes": ["collapse"],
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
