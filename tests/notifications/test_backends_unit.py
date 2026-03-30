"""Unit tests for notification backends."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from notifications.backends import EmailBackend, InAppBackend, SMSBackend
from notifications.models import NotificationType


@pytest.mark.django_db
def test_in_app_backend_returns_true(sample_notification):
    """In-app backend succeeds because notification already exists in DB."""
    backend = InAppBackend()
    assert backend.send(sample_notification) is True


@pytest.mark.django_db
@patch("notifications.backends.EmailMultiAlternatives")
def test_email_backend_sends_email(mock_email_class, sample_notification):
    """Email backend sends using Django EmailMultiAlternatives."""
    backend = EmailBackend()
    result = backend.send(sample_notification)

    assert result is True
    mock_email_class.assert_called_once()
    mock_email_class.return_value.attach_alternative.assert_called_once()
    mock_email_class.return_value.send.assert_called_once_with(fail_silently=False)


@pytest.mark.django_db
def test_email_backend_without_email_returns_false(sample_notification):
    """Email backend should fail gracefully when user has no email."""
    sample_notification.user.email = None
    sample_notification.user.save(update_fields=["email", "updated_at"])
    backend = EmailBackend()

    assert backend.send(sample_notification) is False


@pytest.mark.django_db
@patch("notifications.backends.send_sms")
def test_sms_backend_sends_short_body(mock_send_sms, sample_notification, settings):
    """SMS backend uses merged sms_body metadata and private SMS transport."""
    settings.NOTIFICATION_SMS_ENABLED = True
    mock_send_sms.return_value = True
    sample_notification.user.phone_number = "+1555000111222"
    sample_notification.user.save(update_fields=["phone_number", "updated_at"])
    sample_notification.metadata = {"sms_body": "Short OTP line"}
    sample_notification.save(update_fields=["metadata", "updated_at"])

    backend = SMSBackend()
    assert backend.send(sample_notification) is True
    mock_send_sms.assert_called_once_with("+1555000111222", "Short OTP line")


@pytest.mark.django_db
@patch("notifications.push._deliver_fcm_to_device")
@patch("notifications.push._ensure_firebase_app")
def test_push_backend_sends_when_token_present(
    mock_firebase_app,
    mock_fcm_send,
    user,
):
    """Push backend sends FCM when credentials exist and user has an active token."""
    from notifications.models import DeviceToken, DeviceTokenPlatform, Notification

    mock_firebase_app.return_value = object()
    mock_fcm_send.return_value = "projects/x/messages/0"

    DeviceToken.objects.create(
        user=user,
        token="test-fcm-token",
        platform=DeviceTokenPlatform.ANDROID,
        is_active=True,
    )
    notification = Notification.objects.create(
        user=user,
        notification_type=NotificationType.WORKFLOW_ASSIGNED,
        title_en="Hi",
        title_ar="مرحبا",
        message_en="Body",
        message_ar="نص",
        channels=["push"],
    )

    from notifications.push import PushBackend

    assert PushBackend().send(notification) is True
    mock_fcm_send.assert_called_once()
