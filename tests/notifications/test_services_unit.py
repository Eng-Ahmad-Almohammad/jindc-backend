"""Unit tests for notification services."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from django.test import override_settings

from notifications.models import (
    DeviceToken,
    DeviceTokenPlatform,
    Notification,
    NotificationChannel,
    NotificationPreference,
    NotificationType,
)
from notifications.services import create_notification, filter_channels_by_preferences, get_user_preferences


@pytest.mark.django_db
def test_get_user_preferences_auto_create(user):
    """Preferences should auto-create when missing."""
    assert NotificationPreference.objects.filter(user=user).count() == 0

    preferences = get_user_preferences(user)

    assert preferences.user == user
    assert preferences.email_enabled is True
    assert preferences.in_app_enabled is True
    assert NotificationPreference.objects.filter(user=user).count() == 1


@pytest.mark.django_db
def test_filter_channels_by_preferences_missing_email(user):
    """Email channel should be removed when user has no email."""
    user.email = None
    user.save(update_fields=["email", "updated_at"])
    preferences = NotificationPreference.objects.create(
        user=user,
        email_enabled=True,
        in_app_enabled=True,
    )

    channels = filter_channels_by_preferences(
        user,
        [NotificationChannel.IN_APP, NotificationChannel.EMAIL],
        preferences,
    )

    assert channels == [NotificationChannel.IN_APP]


@pytest.mark.django_db
@override_settings(NOTIFICATION_PUSH_ENABLED=True)
def test_filter_channels_push_requires_active_device_token(user):
    """Push is dropped unless the user has at least one active device token."""
    preferences = NotificationPreference.objects.create(
        user=user,
        email_enabled=True,
        in_app_enabled=True,
        push_enabled=True,
    )

    assert (
        filter_channels_by_preferences(
            user,
            [NotificationChannel.PUSH],
            preferences,
        )
        == []
    )

    DeviceToken.objects.create(
        user=user,
        token="tok1",
        platform=DeviceTokenPlatform.IOS,
        is_active=True,
    )
    assert filter_channels_by_preferences(
        user,
        [NotificationChannel.PUSH],
        preferences,
    ) == [NotificationChannel.PUSH]


@pytest.mark.django_db
@patch("notifications.services.send_notification_async.delay")
@patch("notifications.services.transaction.on_commit")
def test_create_notification_enqueues_async_send(mock_on_commit, mock_delay, user):
    """create_notification enqueues celery task when at least one channel resolves."""
    notification = create_notification(
        user=user,
        notification_type=NotificationType.WORKFLOW_ASSIGNED,
        template_context={"workflow_instance": object()},
    )

    assert isinstance(notification, Notification)
    assert notification.channels
    mock_on_commit.assert_called_once()
    on_commit_callback = mock_on_commit.call_args.args[0]
    on_commit_callback()
    mock_delay.assert_called_once_with(str(notification.id))


@pytest.mark.django_db
@patch("notifications.services.send_notification_async.delay")
def test_create_notification_all_channels_disabled(mock_delay, user):
    """When channels are disabled, notification is still persisted and not queued."""
    NotificationPreference.objects.create(
        user=user,
        email_enabled=False,
        in_app_enabled=False,
        sms_enabled=False,
        push_enabled=False,
    )
    notification = create_notification(
        user=user,
        notification_type=NotificationType.WORKFLOW_SUBMITTED,
        template_context={"workflow_instance": object()},
    )

    assert notification.channels == []
    assert notification.sent_at is not None
    mock_delay.assert_not_called()
