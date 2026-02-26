"""Unit tests for notification backends."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from notifications.backends import EmailBackend, InAppBackend


@pytest.mark.django_db
def test_in_app_backend_returns_true(sample_notification):
    """In-app backend succeeds because notification already exists in DB."""
    backend = InAppBackend()
    assert backend.send(sample_notification) is True


@pytest.mark.django_db
@patch("notifications.backends.send_mail")
def test_email_backend_sends_email(mock_send_mail, sample_notification):
    """Email backend sends using Django's send_mail."""
    backend = EmailBackend()
    result = backend.send(sample_notification)

    assert result is True
    mock_send_mail.assert_called_once()


@pytest.mark.django_db
def test_email_backend_without_email_returns_false(sample_notification):
    """Email backend should fail gracefully when user has no email."""
    sample_notification.user.email = None
    sample_notification.user.save(update_fields=["email", "updated_at"])
    backend = EmailBackend()

    assert backend.send(sample_notification) is False
