"""Notification models."""

from __future__ import annotations

from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.cache import cache
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel
from identity.models import User


def preferences_cache_key(user_id: str) -> str:
    """Build cache key for user notification preferences."""
    return f"notification_preferences_{user_id}"


class NotificationChannel(models.TextChoices):
    """Notification delivery channels."""

    IN_APP = "in_app", _("In-App")
    EMAIL = "email", _("Email")
    SMS = "sms", _("SMS")
    PUSH = "push", _("Push")


class NotificationType(models.TextChoices):
    """Notification business types."""

    WORKFLOW_SUBMITTED = "workflow_submitted", _("Workflow Submitted")
    WORKFLOW_READY_FOR_REVIEW = "workflow_ready_for_review", _(
        "Workflow Ready For Review",
    )
    WORKFLOW_ASSIGNED = "workflow_assigned", _("Workflow Assigned")
    WORKFLOW_APPROVED = "workflow_approved", _("Workflow Approved")
    WORKFLOW_REJECTED = "workflow_rejected", _("Workflow Rejected")
    WORKFLOW_CANCELLED = "workflow_cancelled", _("Workflow Cancelled")
    WORKFLOW_RETURNED = "workflow_returned", _("Workflow Returned")
    WORKFLOW_REOPENED = "workflow_reopened", _("Workflow Reopened")
    WORKFLOW_STATUS_CHANGE = "workflow_status_change", _("Workflow Status Change")
    FEEDBACK_RECEIVED = "feedback_received", _("Feedback Received")
    REGISTRATION_OTP = "registration_otp", _("Registration OTP")
    LOGIN_OTP = "login_otp", _("Login OTP")
    PASSWORD_RESET_OTP = "password_reset_otp", _("Password Reset OTP")
    PASSWORD_CHANGED = "password_changed", _("Password Changed")
    TOPIC_UPDATED = "topic_updated", _("Topic Updated")
    TOPIC_SECTION_UPDATED = "topic_section_updated", _("Topic Section Updated")
    TOPIC_FOLDER_UPDATED = "topic_folder_updated", _("Topic Folder Updated")
    TOPIC_DATASET_UPDATED = "topic_dataset_updated", _("Topic Dataset Updated")
    TOPIC_KPI_UPDATED = "topic_kpi_updated", _("Topic KPI Updated")
    TOPIC_KPI_TRENDS_UPDATED = "topic_kpi_trends_updated", _("Topic KPI Trends Updated")
    TOPIC_DASHBOARD_UPDATED = "topic_dashboard_updated", _("Topic Dashboard Updated")
    TOPIC_CALENDAR_EVENT_UPDATED = "topic_calendar_event_updated", _(
        "Topic Calendar Event Updated",
    )
    CALENDAR_EVENT_REMINDER = "calendar_event_reminder", _(
        "Calendar Event Reminder",
    )
    WORKFLOW_STEP_DEADLINE_EXCEEDED = "workflow_step_deadline_exceeded", _(
        "Workflow Step Deadline Exceeded",
    )
    FEEDBACK_REPLIED = "feedback_replied", _("Feedback Replied")


class Notification(BaseModel):
    """Unified notification model for all channels."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=64,
        choices=NotificationType.choices,
    )

    title_en = models.CharField(max_length=255)
    title_ar = models.CharField(max_length=255)
    message_en = models.TextField()
    message_ar = models.TextField()

    channels = models.JSONField(default=list, blank=True)
    sent_channels = models.JSONField(default=list, blank=True)
    failed_channels = models.JSONField(default=list, blank=True)

    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    object_id = models.CharField(max_length=26, null=True, blank=True)
    related_object = GenericForeignKey("content_type", "object_id")

    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        """Meta options."""

        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_read"]),
            models.Index(fields=["user", "created_at"]),
            models.Index(fields=["notification_type"]),
            models.Index(fields=["is_read", "created_at"]),
        ]

    def __str__(self: "Notification") -> str:
        """Readable representation."""
        return f"{self.notification_type} -> {self.user_id}"

    def mark_as_read(self: "Notification") -> None:
        """Mark notification as read."""
        if self.is_read:
            return
        self.is_read = True
        self.read_at = timezone.now()
        self.save(update_fields=["is_read", "read_at", "updated_at"])


class NotificationPreference(BaseModel):
    """Per-user notification preferences."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="notification_preference",
    )
    email_enabled = models.BooleanField(default=True)
    in_app_enabled = models.BooleanField(default=True)
    sms_enabled = models.BooleanField(default=False)
    push_enabled = models.BooleanField(default=False)
    type_preferences = models.JSONField(default=dict, blank=True)

    def __str__(self: "NotificationPreference") -> str:
        """Readable representation."""
        return f"NotificationPreference<{self.user_id}>"

    def save(self: "NotificationPreference", *args: object, **kwargs: object) -> None:
        """Persist and invalidate cache."""
        super().save(*args, **kwargs)
        cache.delete(preferences_cache_key(str(self.user_id)))

    def delete(
        self: "NotificationPreference",
        *args: object,
        **kwargs: object,
    ) -> tuple[int, dict[str, int]]:
        """Delete and invalidate cache."""
        cache.delete(preferences_cache_key(str(self.user_id)))
        return super().delete(*args, **kwargs)


class DeviceTokenPlatform(models.TextChoices):
    """Supported device platforms for future push notifications."""

    IOS = "ios", _("iOS")
    ANDROID = "android", _("Android")
    WEB = "web", _("Web")


class DeviceToken(BaseModel):
    """Prepared model for future push notifications."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="notification_device_tokens",
    )
    token = models.CharField(max_length=255, unique=True)
    platform = models.CharField(max_length=20, choices=DeviceTokenPlatform.choices)
    is_active = models.BooleanField(default=True)

    class Meta:
        """Meta options."""

        indexes = [
            models.Index(fields=["user", "is_active"]),
        ]
