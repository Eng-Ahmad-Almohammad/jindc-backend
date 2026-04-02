"""Integration tests for UC-LG-001 login flow."""

from datetime import timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework import status

from identity.models import OTPVerification, OTPVerificationPurposeChoices, User


@pytest.fixture
def verified_user(db):
    """Create a verified user that can log in."""
    user = User.objects.create_user(
        email="ahmad.login@example.com",
        password="StrongPass123!",
        full_name="Ahmad Login",
        phone_number="+962791234567",
        is_verified=True,
        is_active=True,
    )
    return user


@pytest.mark.django_db
class TestLoginFlow:
    """Covers DOS-1851..DOS-1854 backend cases for login."""

    def test_login_validation_requires_credentials(self, api_client):
        """TC-LG-001.001: login payload validation."""
        resp = api_client.post("/api/v1/auth/login/", data={}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        body = resp.json()
        assert body["success"] is False

    def test_login_fails_with_invalid_credentials(self, api_client, verified_user):
        """TC-LG-001.003: invalid credentials should fail."""
        resp = api_client.post(
            "/api/v1/auth/login/",
            data={"email": verified_user.email, "password": "WrongPass123!"},
            format="json",
        )
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED
        body = resp.json()
        assert body["success"] is False

    def test_login_attempt_limit_temporary_block(
        self, api_client, verified_user, settings
    ):
        """TC-LG-001.004: lock account/login after repeated failed attempts."""
        settings.LOGIN_MAX_FAILED_ATTEMPTS = 3
        settings.LOGIN_LOCKOUT_SECONDS = 120
        cache.clear()

        payload = {"email": verified_user.email, "password": "WrongPass123!"}

        r1 = api_client.post("/api/v1/auth/login/", data=payload, format="json")
        r2 = api_client.post("/api/v1/auth/login/", data=payload, format="json")
        r3 = api_client.post("/api/v1/auth/login/", data=payload, format="json")

        assert r1.status_code == status.HTTP_401_UNAUTHORIZED
        assert r2.status_code == status.HTTP_401_UNAUTHORIZED
        assert r3.status_code == status.HTTP_429_TOO_MANY_REQUESTS

        body = r3.json()
        assert body["success"] is False
        assert body["error"]["code"] == "login_temporarily_blocked"

    def test_expired_otp_is_rejected(self, api_client):
        """TC-LG-001.005: expired OTP should be rejected by verification endpoint."""
        user = User.objects.create_user(
            email="otp.expired@example.com",
            password="StrongPass123!",
            full_name="OTP Expired",
            phone_number="+962790000001",
            is_verified=False,
            is_active=True,
        )

        otp, raw_code = OTPVerification.create_otp(
            user=user,
            purpose=OTPVerificationPurposeChoices.REGISTRATION,
            expires_in_minutes=10,
        )
        otp.expires_at = timezone.now() - timedelta(minutes=1)
        otp.save(update_fields=["expires_at", "updated_at"])

        resp = api_client.post(
            "/api/v1/auth/verify-otp/",
            data={
                "email": user.email,
                "code": raw_code,
                "purpose": "REGISTRATION",
            },
            format="json",
        )

        assert resp.status_code == status.HTTP_400_BAD_REQUEST
        body = resp.json()
        assert body["success"] is False
        assert body["error"]["success"] is False
