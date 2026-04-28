"""Service layer for notification creation and delivery."""

from __future__ import annotations

import logging
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from identity.models import User
from notifications.models import (
    DeviceToken,
    Notification,
    NotificationChannel,
    NotificationPreference,
    preferences_cache_key,
)
from notifications.tasks import send_notification_async, send_notification_batch_async
from notifications.templates import build_notification_content

logger = logging.getLogger(__name__)

_TEMPLATE_METADATA_WHITELIST = {"otp_code", "sms_body"}


def _merge_email_metadata(
    metadata: dict[str, Any] | None,
    template_context: dict[str, Any] | None,
) -> dict[str, Any]:
    """Merge whitelisted keys from template_context into metadata for email/SMS rendering."""
    merged = dict(metadata) if metadata else {}
    if template_context:
        for key in _TEMPLATE_METADATA_WHITELIST:
            if key in template_context:
                merged[key] = template_context[key]
    return merged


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
            "sms_enabled": True,
            "push_enabled": True,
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
            and getattr(settings, "NOTIFICATION_PUSH_ENABLED", True)
            and DeviceToken.objects.filter(user=user, is_active=True).exists()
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
        template_context=template_context,
    )
    merged_metadata = _merge_email_metadata(metadata, template_context)
    notification = Notification.objects.create(
        user=user,
        notification_type=notification_type,
        title_en=title_en or content["title_en"],
        title_ar=title_ar or content["title_ar"],
        message_en=message_en or content["message_en"],
        message_ar=message_ar or content["message_ar"],
        channels=resolved_channels,
        related_object=related_object,
        metadata=merged_metadata,
    )
    logger.info(
        "Notification created",
        extra={
            "event": "notifications.notification.created",
            "notification_id": str(notification.id),
            "user_id": str(user.id),
            "notification_type": notification_type,
            "requested_channels_count": len(requested_channels),
            "resolved_channels_count": len(resolved_channels),
        },
    )

    if resolved_channels:
        # Enqueue async delivery only after the transaction commits
        transaction.on_commit(
            lambda: send_notification_async.delay(str(notification.id)),
        )
        logger.info(
            "Notification async delivery enqueued",
            extra={
                "event": "notifications.notification.delivery_enqueued",
                "notification_id": str(notification.id),
                "channels": resolved_channels,
            },
        )
    else:
        notification.sent_at = timezone.now()
        notification.save(update_fields=["sent_at", "updated_at"])
        logger.info(
            "Notification marked sent without delivery channels",
            extra={
                "event": "notifications.notification.marked_sent.no_channels",
                "notification_id": str(notification.id),
            },
        )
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
    logger.info(
        "Bulk notification creation started",
        extra={
            "event": "notifications.bulk_creation.started",
            "users_count": len(users),
            "notification_type": notification_type,
        },
    )
    # Bulk fetch preferences to avoid N+1
    user_ids = [user.id for user in users]

    # Fetch all preferences in one query
    existing_prefs = {
        pref.user_id: pref
        for pref in NotificationPreference.objects.filter(user_id__in=user_ids)
    }

    # Build preferences dict, creating defaults for missing ones
    preferences_map: dict[str, NotificationPreference] = {}
    prefs_to_create: list[NotificationPreference] = []

    for user in users:
        cache_key = preferences_cache_key(str(user.id))
        cached = cache.get(cache_key)
        if cached is not None:
            preferences_map[str(user.id)] = cached
        elif user.id in existing_prefs:
            pref = existing_prefs[user.id]
            preferences_map[str(user.id)] = pref
            cache.set(
                cache_key,
                pref,
                timeout=getattr(
                    settings,
                    "NOTIFICATION_PREFERENCES_CACHE_TIMEOUT",
                    300,
                ),
            )
        else:
            # Create default preference (will bulk_create later)
            pref = NotificationPreference(
                user=user,
                email_enabled=True,
                in_app_enabled=True,
                sms_enabled=False,
                push_enabled=False,
            )
            prefs_to_create.append(pref)
            preferences_map[str(user.id)] = pref

    # Bulk create missing preferences
    if prefs_to_create:
        NotificationPreference.objects.bulk_create(prefs_to_create)
        # Cache the newly created ones
        for pref in prefs_to_create:
            cache.set(
                preferences_cache_key(str(pref.user_id)),
                pref,
                timeout=getattr(
                    settings,
                    "NOTIFICATION_PREFERENCES_CACHE_TIMEOUT",
                    300,
                ),
            )

    notifications: list[Notification] = []
    default_channels = get_default_channels_for_type(notification_type)
    content = build_notification_content(
        notification_type,
        template_context=template_context,
    )
    merged_metadata = _merge_email_metadata(metadata, template_context)

    for user in users:
        preferences = preferences_map[str(user.id)]
        channels = filter_channels_by_preferences(
            user,
            default_channels,
            preferences,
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
                metadata=merged_metadata,
            ),
        )

    created = Notification.objects.bulk_create(notifications)
    notification_ids = [str(item.id) for item in created if item.channels]
    batch_size = getattr(settings, "NOTIFICATION_BATCH_SIZE", 10)
    logger.info(
        "Bulk notifications created",
        extra={
            "event": "notifications.bulk_creation.completed",
            "created_count": len(created),
            "dispatchable_count": len(notification_ids),
            "batch_size": batch_size,
        },
    )

    # Enqueue async delivery for all created notifications only after commit
    if notification_ids:

        def _enqueue_batches() -> None:
            for idx in range(0, len(notification_ids), batch_size):
                send_notification_batch_async.delay(
                    notification_ids[idx : idx + batch_size],  # noqa: E203
                )

        transaction.on_commit(_enqueue_batches)
        logger.info(
            "Bulk notification batch dispatch enqueued",
            extra={
                "event": "notifications.bulk_creation.dispatch_enqueued",
                "dispatchable_count": len(notification_ids),
                "batch_size": batch_size,
            },
        )

    return created
