"""Unit tests for notification tasks."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from notifications.models import Notification
from notifications.tasks import send_notification_async


@pytest.mark.django_db
@patch("notifications.tasks.get_channel_backends")
def test_send_notification_async_tracks_sent_and_failed(
    mock_backends, sample_notification
):
    """Task should track sent and failed channels per backend outcomes."""
    in_app_backend = type("InAppBackendMock", (), {"send": lambda self, n: True})()
    email_backend = type("EmailBackendMock", (), {"send": lambda self, n: False})()
    mock_backends.return_value = {"in_app": in_app_backend, "email": email_backend}

    send_notification_async(notification_id=str(sample_notification.id))
    sample_notification.refresh_from_db()

    assert "in_app" in sample_notification.sent_channels
    assert "email" in sample_notification.failed_channels
    assert sample_notification.sent_at is not None


@pytest.mark.django_db
def test_send_notification_async_missing_notification_no_crash():
    """Missing notification IDs should be ignored safely."""
    send_notification_async(notification_id="01ARZ3NDEKTSV4RRFFQ69G5FAV")

    assert Notification.objects.count() == 0
