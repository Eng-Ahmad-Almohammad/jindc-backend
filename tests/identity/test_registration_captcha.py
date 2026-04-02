"""Tests for citizen registration CAPTCHA validation."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from django.test import RequestFactory
from rest_captcha.serializers import RestCaptchaSerializer

from identity.serializers import CitizenRegistrationSerializer


def _make_request():
    """Create a minimal DRF/serializer request context object."""
    factory = RequestFactory()
    return factory.post("/api/v1/auth/register/", data={})


def _base_registration_payload() -> dict[str, object]:
    """Valid registration payload excluding captcha fields."""
    return {
        "email": "captcha.user@example.com",
        "password": "StrongPass123!",
        "full_name": "Ahmed Ali",
        "phone_number": "+962791234567",
        "birthdate": "1990-01-01",
        "accept_policy": True,
        "identity_number": "123456789",
    }


@pytest.mark.django_db
def test_registration_requires_captcha_key_and_value():
    request = _make_request()
    serializer = CitizenRegistrationSerializer(
        data=_base_registration_payload(),
        context={"request": request},
    )
    assert not serializer.is_valid()

    # The exact error structure is handled by drf-standardized-errors middleware,
    # but serializer-level errors should reference the missing captcha fields.
    errors = serializer.errors
    assert "captcha_key" in errors or "captcha_value" in errors


@pytest.mark.django_db
def test_registration_invalid_captcha_fails():
    request = _make_request()
    payload = {
        **_base_registration_payload(),
        "captcha_key": "invalid_key",
        "captcha_value": "invalid_answer",
    }
    serializer = CitizenRegistrationSerializer(
        data=payload,
        context={"request": request},
    )
    assert not serializer.is_valid()

    # Most implementations attach the error to captcha_value; tolerate shape differences.
    errors = serializer.errors
    assert (
        "captcha_value" in errors
        or "captcha_key" in errors
        or "non_field_errors" in errors
    )


@pytest.mark.django_db
def test_registration_accepts_payload_when_captcha_validation_is_mocked():
    request = _make_request()
    payload = {
        **_base_registration_payload(),
        "captcha_key": "any_key",
        "captcha_value": "any_answer",
    }

    # Bypass drf-captcha internal checks so this test only covers our serializer wiring.
    with (
        patch.object(RestCaptchaSerializer, "validate", lambda self, attrs: attrs),
        patch.object(
            RestCaptchaSerializer,
            "validate_captcha_key",
            lambda self, value: value,
            create=True,
        ),
        patch.object(
            RestCaptchaSerializer,
            "validate_captcha_value",
            lambda self, value: value,
            create=True,
        ),
    ):
        serializer = CitizenRegistrationSerializer(
            data=payload,
            context={"request": request},
        )
        assert serializer.is_valid(), serializer.errors
