"""Serializers for calendar events."""

from typing import Any

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from calendar_events.models import CalendarEvent, CalendarEventReminder
from content.models import ContentNode
from utils.exceptions import FileSizeExceededError, InvalidFileTypeError
from utils.file import validate_file_by_size_and_mime_type


class ContentNodeSimpleSerializer(serializers.ModelSerializer):
    """Simple serializer for ContentNode with just id and names."""

    class Meta:
        """Meta options."""

        model = ContentNode
        fields = ["id", "name_ar", "name_en"]
        read_only_fields = ["id", "name_ar", "name_en"]


class CalendarEventSerializer(serializers.ModelSerializer):
    """Public serializer for CalendarEvent."""

    topic = ContentNodeSimpleSerializer(read_only=True)
    section = ContentNodeSimpleSerializer(read_only=True, allow_null=True)
    occurrence_date = serializers.DateTimeField(read_only=True, required=False)
    is_reminder = serializers.BooleanField(
        read_only=True,
        source="has_reminder",
        default=False,
    )

    class Meta:
        """Meta options."""

        model = CalendarEvent
        fields = [
            "id",
            "event_date",
            "occurrence_date",
            "is_reminder",
            "url",
            "name_ar",
            "name_en",
            "topic",
            "section",
            "description_ar",
            "description_en",
            "place_ar",
            "place_en",
            "recurrence",
            "event_color",
            "image",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "occurrence_date",
            "is_reminder",
        ]


class CalendarEventAdminSerializer(serializers.ModelSerializer):
    """Admin serializer for CalendarEvent (CRUD)."""

    topic_detail = ContentNodeSimpleSerializer(read_only=True, source="topic")
    section_detail = ContentNodeSimpleSerializer(
        read_only=True,
        allow_null=True,
        source="section",
    )

    class Meta:
        """Meta options."""

        model = CalendarEvent
        fields = [
            "id",
            "event_date",
            "url",
            "name_ar",
            "name_en",
            "topic",
            "section",
            "topic_detail",
            "section_detail",
            "description_ar",
            "description_en",
            "place_ar",
            "place_en",
            "recurrence",
            "event_color",
            "image",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_topic(
        self: "CalendarEventAdminSerializer",
        value: ContentNode,
    ) -> ContentNode:
        """Validate that topic is of type 'topic'."""
        if value.type != "topic":
            raise serializers.ValidationError(
                {
                    "topic": [_("Topic must be a ContentNode with type 'topic'.")],
                },
                code="invalid",
            )
        return value

    def validate_section(
        self: "CalendarEventAdminSerializer",
        value: ContentNode | None,
    ) -> ContentNode | None:
        """Validate that section is of type 'section'."""
        if value and value.type != "section":
            raise serializers.ValidationError(
                {
                    "section": [
                        _("Section must be a ContentNode with type 'section'."),
                    ],
                },
                code="invalid",
            )
        return value

    def validate(self: "CalendarEventAdminSerializer", attrs: dict) -> dict:
        """Validate that section belongs to topic if provided."""
        topic = attrs.get("topic") or (self.instance.topic if self.instance else None)
        section = attrs.get("section")

        if section and topic and section.parent_id != topic.id:
            # Check if section belongs to topic
            raise serializers.ValidationError(
                {
                    "section": [_("Section must belong to the selected topic.")],
                },
                code="invalid",
            )

        return attrs

    def validate_image(self: "CalendarEventAdminSerializer", value: Any) -> object:
        """Validate image size and type."""
        if value:
            try:
                validate_file_by_size_and_mime_type(
                    file=value,
                    max_size_mb=5,
                    allowed_types=["PNG", "JPG", "JPEG"],
                )
            except FileSizeExceededError as e:
                raise serializers.ValidationError(str(e), code="max_file_size")
            except InvalidFileTypeError as e:
                raise serializers.ValidationError(str(e), code="invalid_mime_type")
        return value

    def validate_event_color(
        self: "CalendarEventAdminSerializer",
        value: str,
    ) -> str:
        """Validate event color is a valid hex color code."""
        import re

        if not re.match(r"^#[0-9A-Fa-f]{6}$", value):
            raise serializers.ValidationError(
                [_("Color must be a valid hex color code (e.g., #10b981)")],
                code="invalid_color",
            )
        return value

    def update(
        self: "CalendarEventAdminSerializer",
        instance: CalendarEvent,
        validated_data: dict,
    ) -> CalendarEvent:
        """Update calendar event."""
        validated_data.pop("event_date", None)
        return super().update(instance, validated_data)


class CalendarEventReminderSerializer(serializers.ModelSerializer):
    """Serializer for citizen calendar event reminders (create/list/detail)."""

    calendar_event_detail = CalendarEventSerializer(
        source="calendar_event",
        read_only=True,
    )
    reminder_offset_display = serializers.CharField(
        read_only=True,
        source="get_reminder_offset_display",
    )

    class Meta:
        """Meta options."""

        model = CalendarEventReminder
        fields = [
            "id",
            "calendar_event",
            "calendar_event_detail",
            "reminder_offset",
            "reminder_offset_display",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "calendar_event_detail",
            "reminder_offset_display",
        ]
        extra_kwargs = {
            "calendar_event": {"write_only": True},
        }

    def validate_calendar_event(
        self: "CalendarEventReminderSerializer",
        value: CalendarEvent,
    ) -> CalendarEvent:
        """Ensure the calendar event exists (and is not in the past for no_repeat)."""
        from django.utils import timezone as dj_timezone

        if value.event_date < dj_timezone.now() and value.recurrence == "no_repeat":
            raise serializers.ValidationError(
                _("Cannot set a reminder for a past event."),
                code="past_event",
            )
        return value

    def validate(self: "CalendarEventReminderSerializer", attrs: dict) -> dict:
        """Prevent duplicate reminders per (user, calendar_event)."""
        attrs = super().validate(attrs)
        request = self.context.get("request")
        user = getattr(request, "user", None)
        event = attrs.get("calendar_event")

        # On create, enforce uniqueness at serializer level to avoid DB IntegrityError.
        if self.instance is None and user and user.is_authenticated and event:
            exists = CalendarEventReminder.objects.filter(
                user=user,
                calendar_event=event,
            ).exists()
            if exists:
                raise serializers.ValidationError(
                    {
                        "calendar_event": [
                            _("You already created a reminder for this event."),
                        ],
                    },
                    code="unique",
                )
        return attrs
