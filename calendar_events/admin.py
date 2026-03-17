"""Admin configuration for calendar events."""

from django.contrib import admin

from calendar_events.models import CalendarEvent, CalendarEventReminder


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


@admin.register(CalendarEventReminder)
class CalendarEventReminderAdmin(admin.ModelAdmin):
    """Admin interface for CalendarEventReminder."""

    list_display = [
        "id",
        "user",
        "calendar_event",
        "reminder_offset",
        "created_at",
        "updated_at",
    ]
    list_filter = ["reminder_offset", "created_at"]
    search_fields = [
        "user__email",
        "calendar_event__name_en",
        "calendar_event__name_ar",
    ]
    readonly_fields = ["id", "created_at", "updated_at"]
    raw_id_fields = ["user", "calendar_event"]
