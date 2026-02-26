"""Unit tests for notification models."""

from __future__ import annotations

import pytest

from notifications.models import DeviceToken, DeviceTokenPlatform, NotificationPreference


@pytest.mark.django_db
def test_notification_preference_save_invalidates_cache(user, settings):
    """Saving preferences should invalidate cached object."""
    from django.core.cache import cache

    preference = NotificationPreference.objects.create(user=user)
    cache_key = f"notification_preferences_{user.id}"
    cache.set(cache_key, preference, timeout=60)

    preference.email_enabled = False
    preference.save()

    assert cache.get(cache_key) is None


@pytest.mark.django_db
def test_device_token_creation(user):
    """Device token model can be created for future push support."""
    device_token = DeviceToken.objects.create(
        user=user,
        token="device-token-1",
        platform=DeviceTokenPlatform.WEB,
        is_active=True,
    )

    assert device_token.id is not None
    assert device_token.user == user
    assert device_token.platform == DeviceTokenPlatform.WEB


@pytest.mark.django_db
def test_notification_mark_as_read(sample_notification):
    """Notification mark_as_read sets flags and timestamps."""
    assert sample_notification.is_read is False
    assert sample_notification.read_at is None

    sample_notification.mark_as_read()
    sample_notification.refresh_from_db()

    assert sample_notification.is_read is True
    assert sample_notification.read_at is not None
