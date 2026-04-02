"""Tests for OTP channel resolution (email + SMS)."""

from __future__ import annotations

import pytest
from django.test import override_settings

from identity.services import _resolve_otp_channels
from notifications.models import NotificationChannel
from notifications.services import get_user_preferences


@pytest.mark.django_db
@override_settings(NOTIFICATION_EMAIL_ENABLED=True, NOTIFICATION_SMS_ENABLED=True)
def test_resolve_otp_channels_includes_email_and_sms_when_allowed(django_user_model):
    """When email, phone, and prefs allow, both channels are requested."""
    user = django_user_model.objects.create_user(
        email="otp-ch@example.com",
        password="secret123",
        full_name="OTP User",
    )
    user.phone_number = "+1555000111223"
    user.save(update_fields=["phone_number", "updated_at"])
    prefs = get_user_preferences(user)
    prefs.sms_enabled = True
    prefs.save(update_fields=["sms_enabled", "updated_at"])

    channels = _resolve_otp_channels(user)
    assert NotificationChannel.EMAIL in channels
    assert NotificationChannel.SMS in channels


@pytest.mark.django_db
@override_settings(NOTIFICATION_EMAIL_ENABLED=True, NOTIFICATION_SMS_ENABLED=True)
def test_resolve_otp_channels_sms_only_when_no_email(django_user_model):
    """SMS-only users get SMS when phone and prefs allow."""
    user = django_user_model.objects.create_user(
        email="sms-only@example.com",
        password="secret123",
        full_name="SMS User",
    )
    user.email = None
    user.phone_number = "+1555000111224"
    user.save(update_fields=["email", "phone_number", "updated_at"])
    prefs = get_user_preferences(user)
    prefs.sms_enabled = True
    prefs.save(update_fields=["sms_enabled", "updated_at"])

    channels = _resolve_otp_channels(user)
    assert channels == [NotificationChannel.SMS]
