"""Admin configuration for calendar events."""

from django.contrib import admin

from calendar_events.models import CalendarEvent


@admin.register(CalendarEvent)
class CalendarEventAdmin(admin.ModelAdmin):
    """Admin interface for CalendarEvent."""

    list_display = [
        "id",
        "name_ar",
        "name_en",
        "event_date",
        "topic",
        "section",
        "recurrence",
        "created_at",
        "updated_at",
    ]
    list_filter = [
        "recurrence",
        "event_date",
        "topic",
        "created_at",
        "updated_at",
    ]
    search_fields = [
        "name_ar",
        "name_en",
        "description_ar",
        "description_en",
        "place_ar",
        "place_en",
    ]
    readonly_fields = [
        "id",
        "created_at",
        "updated_at",
    ]
    fields = [
        "id",
        "event_date",
        "name_ar",
        "name_en",
        "topic",
        "section",
        "description_ar",
        "description_en",
        "place_ar",
        "place_en",
        "recurrence",
        "image",
        "created_at",
        "updated_at",
    ]
    autocomplete_fields = ["topic", "section"]
