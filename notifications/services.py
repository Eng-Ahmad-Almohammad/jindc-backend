"""Service layer for notification creation and delivery."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from identity.models import User
from notifications.models import Notification, NotificationChannel, NotificationPreference, preferences_cache_key
from notifications.tasks import send_notification_async, send_notification_batch_async
from notifications.templates import build_notification_content


def get_user_preferences(user: User) -> NotificationPreference:
    """Return user notification preferences, creating defaults when missing."""
    cache_key = preferences_cache_key(str(user.id))
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    preferences, _ = NotificationPreference.objects.get_or_create(
        user=user,
        defaults={
            "email_enabled": True,
            "in_app_enabled": True,
            "sms_enabled": False,
            "push_enabled": False,
        },
    )
    cache.set(
        cache_key,
        preferences,
        timeout=getattr(settings, "NOTIFICATION_PREFERENCES_CACHE_TIMEOUT", 300),
    )
    return preferences


def get_default_channels_for_type(notification_type: str) -> list[str]:
    """Resolve default channels by type."""
    default_map = getattr(
        settings,
        "NOTIFICATION_DEFAULT_CHANNELS",
        {},
    )
    configured = default_map.get(notification_type)
    if configured:
        return configured
    return [NotificationChannel.IN_APP, NotificationChannel.EMAIL]


def filter_channels_by_preferences(
    user: User,
    channels: list[str],
    preferences: NotificationPreference,
) -> list[str]:
    """Filter requested channels by user preferences and contact data."""
    allowed: list[str] = []
    for channel in channels:
        if channel == NotificationChannel.IN_APP and preferences.in_app_enabled:
            if getattr(settings, "NOTIFICATION_IN_APP_ENABLED", True):
                allowed.append(channel)
        elif channel == NotificationChannel.EMAIL and preferences.email_enabled:
            if getattr(settings, "NOTIFICATION_EMAIL_ENABLED", True) and user.email:
                allowed.append(channel)
        elif channel == NotificationChannel.SMS and preferences.sms_enabled:
            if (
                getattr(settings, "NOTIFICATION_SMS_ENABLED", False)
                and user.phone_number
            ):
                allowed.append(channel)
        elif (
            channel == NotificationChannel.PUSH
            and preferences.push_enabled
            and getattr(settings, "NOTIFICATION_PUSH_ENABLED", False)
        ):
            allowed.append(channel)
    return sorted(set(allowed))


def create_notification(
    *,
    user: User,
    notification_type: str,
    channels: list[str] | None = None,
    related_object: Any | None = None,
    metadata: dict[str, Any] | None = None,
    template_context: dict[str, Any] | None = None,
    title_en: str | None = None,
    title_ar: str | None = None,
    message_en: str | None = None,
    message_ar: str | None = None,
) -> Notification:
    """Create a notification and enqueue async delivery."""
    preferences = get_user_preferences(user)
    requested_channels = channels or get_default_channels_for_type(notification_type)
    resolved_channels = filter_channels_by_preferences(
        user,
        requested_channels,
        preferences,
    )

    content = build_notification_content(
        notification_type,
        **(template_context or {}),
    )
    notification = Notification.objects.create(
        user=user,
        notification_type=notification_type,
        title_en=title_en or content["title_en"],
        title_ar=title_ar or content["title_ar"],
        message_en=message_en or content["message_en"],
        message_ar=message_ar or content["message_ar"],
        channels=resolved_channels,
        related_object=related_object,
        metadata=metadata or {},
    )

    if resolved_channels:
        send_notification_async.delay(str(notification.id))
    else:
        notification.sent_at = timezone.now()
        notification.save(update_fields=["sent_at", "updated_at"])
    return notification


def create_bulk_notifications(
    *,
    users: list[User],
    notification_type: str,
    related_object: Any | None = None,
    metadata: dict[str, Any] | None = None,
    template_context: dict[str, Any] | None = None,
) -> list[Notification]:
    """Create notifications in bulk and dispatch in batches."""
    notifications: list[Notification] = []
    for user in users:
        preferences = get_user_preferences(user)
        channels = filter_channels_by_preferences(
            user,
            get_default_channels_for_type(notification_type),
            preferences,
        )
        content = build_notification_content(
            notification_type,
            **(template_context or {}),
        )
        notifications.append(
            Notification(
                user=user,
                notification_type=notification_type,
                title_en=content["title_en"],
                title_ar=content["title_ar"],
                message_en=content["message_en"],
                message_ar=content["message_ar"],
                channels=channels,
                related_object=related_object,
                metadata=metadata or {},
            ),
        )

    created = Notification.objects.bulk_create(notifications)
    notification_ids = [str(item.id) for item in created if item.channels]
    batch_size = getattr(settings, "NOTIFICATION_BATCH_SIZE", 10)
    for idx in range(0, len(notification_ids), batch_size):
        send_notification_batch_async.delay(
            notification_ids[idx : idx + batch_size],  # noqa: E203
        )
    return created
