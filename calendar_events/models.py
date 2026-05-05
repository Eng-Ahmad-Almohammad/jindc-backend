"""Calendar models for managing events."""

from django.core.exceptions import ValidationError
from django.core.validators import MaxLengthValidator, MinLengthValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from content.models import ContentNode
from core.models import BaseModel
from identity.models import User
from storage_utils.backends import ProxiedS3MediaStorage
from utils.upload import calendar_event_image_upload_path


class ReminderOffsetChoices(models.TextChoices):
    """When to send the reminder relative to the event date."""

    ONE_DAY_BEFORE = "one_day_before", _("One Day Before")
    ONE_WEEK_BEFORE = "one_week_before", _("One Week Before")


class RecurrenceChoices(models.TextChoices):
    """Recurrence choices for calendar events."""

    NO_REPEAT = "no_repeat", _("No Repeat")
    YEARLY = "yearly", _("Yearly")
    QUARTERLY = "quarterly", _("Quarterly")
    MONTHLY = "monthly", _("Monthly")


class CalendarEvent(BaseModel):
    """Calendar event model with recurrence support."""

    url = models.URLField(
        _("URL"),
        help_text=_("URL for the calendar event"),
        blank=True,
        null=True,
    )
    event_date = models.DateTimeField(
        _("Event Date"),
        help_text=_("Date and time when the event starts"),
    )
    name_ar = models.CharField(
        _("Name (Arabic)"),
        max_length=200,
        validators=[MinLengthValidator(2), MaxLengthValidator(200)],
        help_text=_("Event name in Arabic"),
    )
    name_en = models.CharField(
        _("Name (English)"),
        max_length=200,
        validators=[MinLengthValidator(2), MaxLengthValidator(200)],
        help_text=_("Event name in English"),
    )
    topic = models.ForeignKey(
        ContentNode,
        on_delete=models.CASCADE,
        related_name="topic_calendar_events",
        limit_choices_to={"type": "topic"},
        verbose_name=_("Related Topic"),
        help_text=_("Topic this event is related to (required)"),
    )
    section = models.ForeignKey(
        ContentNode,
        on_delete=models.SET_NULL,
        related_name="section_calendar_events",
        limit_choices_to={"type": "section"},
        null=True,
        blank=True,
        verbose_name=_("Related Section"),
        help_text=_(
            "Section this event is related to (optional, must belong to the topic)",
        ),
    )
    description_ar = models.TextField(
        _("Description (Arabic)"),
        validators=[MinLengthValidator(2), MaxLengthValidator(500)],
        help_text=_("Event description in Arabic"),
    )
    description_en = models.TextField(
        _("Description (English)"),
        validators=[MinLengthValidator(2), MaxLengthValidator(500)],
        help_text=_("Event description in English"),
    )
    place_ar = models.CharField(
        _("Place (Arabic)"),
        max_length=200,
        validators=[MinLengthValidator(2), MaxLengthValidator(200)],
        help_text=_("Event place/location in Arabic"),
    )
    place_en = models.CharField(
        _("Place (English)"),
        max_length=200,
        validators=[MinLengthValidator(2), MaxLengthValidator(200)],
        help_text=_("Event place/location in English"),
    )
    recurrence = models.CharField(
        _("Recurrence"),
        max_length=50,
        choices=RecurrenceChoices.choices,
        default=RecurrenceChoices.NO_REPEAT,
        help_text=_("How often this event repeats"),
    )
    event_color = models.CharField(
        _("Event Color"),
        max_length=7,
        help_text=_("Hex color code for the event (e.g., #10b981)"),
    )
    image = models.ImageField(
        _("Image"),
        storage=ProxiedS3MediaStorage(),
        upload_to=calendar_event_image_upload_path,
        help_text=_("Event image (PNG, JPG, JPEG - max 5MB)"),
        blank=True,
        null=True,
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Calendar Event")
        verbose_name_plural = _("Calendar Events")
        ordering = ["event_date", "-created_at"]
        indexes = [
            models.Index(fields=["event_date"]),
            models.Index(fields=["topic", "event_date"]),
        ]

    def clean(self: "CalendarEvent") -> None:
        """Validate that section belongs to topic if provided."""
        if self.section:
            if self.section.type != "section":
                raise ValidationError(
                    _("Section must be a ContentNode with type 'section'."),
                )
            if self.topic and self.section.parent != self.topic:
                raise ValidationError(
                    _("Section must belong to the selected topic."),
                )
        super().clean()

    def save(self: "CalendarEvent", *args: object, **kwargs: object) -> "CalendarEvent":
        """Override save to call clean validation."""
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self: "CalendarEvent") -> str:
        """Return string representation."""
        return f"CalendarEvent<{self.id}>"


class CalendarEventReminder(BaseModel):
    """Citizen reminder for a calendar event (email + in-app at chosen time)."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="calendar_event_reminders",
        verbose_name=_("User"),
    )
    calendar_event = models.ForeignKey(
        CalendarEvent,
        on_delete=models.CASCADE,
        related_name="reminders",
        verbose_name=_("Calendar Event"),
    )
    reminder_offset = models.CharField(
        _("Reminder Offset"),
        max_length=32,
        choices=ReminderOffsetChoices.choices,
        help_text=_("Send reminder one day before or one week before the event"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Calendar Event Reminder")
        verbose_name_plural = _("Calendar Event Reminders")
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "calendar_event"],
                name="unique_user_calendar_event_reminder",
            ),
        ]
        indexes = [
            models.Index(fields=["user"]),
            models.Index(fields=["calendar_event"]),
        ]

    def __str__(self: "CalendarEventReminder") -> str:
        """Return string representation."""
        return f"CalendarEventReminder<user={self.user_id}, event={self.calendar_event_id}>"
