"""Tests for master OTP bypass.

When enabled, the configured `MASTER_OTP_VALUE` should validate OTP
verification requests regardless of stored/expired OTPVerification records.
"""

import pytest
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from rest_framework import status

from identity.models import IdentityProviderAccount, OTPVerification, ProvidersChoices, User


@pytest.mark.django_db
class TestMasterOTPBypass:
    """Master OTP should bypass OTP verification for all purposes."""

    @pytest.fixture(autouse=True)
    def _enable_master_otp(self, settings) -> None:
        settings.MASTER_OTP_ENABLED = True
        settings.MASTER_OTP_VALUE = "999999"

    def test_master_otp_registration_verifies_user(
        self,
        api_client,
    ) -> None:
        user = User.objects.create_user(
            email="master.reg@example.com",
            password="StrongPass123!",
            full_name="Master Reg",
            phone_number="+962790000000",
            is_verified=False,
            is_active=True,
        )

        resp = api_client.post(
            reverse("verify_otp"),
            data={
                "email": user.email,
                "code": "999999",
                "purpose": "REGISTRATION",
            },
            format="json",
        )

        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert body["success"] is True
        assert body["data"]["user"]["id"] == str(user.id)
        user.refresh_from_db()
        assert user.is_verified is True

        # Ensure we did not need to create OTPVerification rows
        assert not OTPVerification.objects.filter(user=user).exists()

    def test_master_otp_login_returns_tokens(
        self,
        api_client,
    ) -> None:
        user = User.objects.create_user(
            email="master.login@example.com",
            password="StrongPass123!",
            full_name="Master Login",
            phone_number="+962790000001",
            is_verified=False,
            is_active=True,
        )
        IdentityProviderAccount.objects.create(
            user=user,
            provider=ProvidersChoices.LOCAL,
            external_user_id=str(user.id),
            allows_citizen_context=False,
            allows_employee_context=True,
            is_active=True,
        )

        resp = api_client.post(
            reverse("verify_otp"),
            data={
                "email": user.email,
                "code": "999999",
                "purpose": "LOGIN",
            },
            format="json",
        )

        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert body["success"] is True
        assert "access" in body["data"]
        assert "refresh" in body["data"]
        user.refresh_from_db()
        assert user.is_verified is True

    def test_master_otp_password_reset_returns_reset_token(
        self,
        api_client,
    ) -> None:
        user = User.objects.create_user(
            email="master.reset@example.com",
            password="StrongPass123!",
            full_name="Master Reset",
            phone_number="+962790000002",
            is_verified=False,
            is_active=True,
        )

        resp = api_client.post(
            reverse("verify_otp"),
            data={
                "email": user.email,
                "code": "999999",
                "purpose": "PASSWORD_RESET",
            },
            format="json",
        )

        assert resp.status_code == status.HTTP_200_OK
        body = resp.json()
        assert body["success"] is True
        assert body["data"]["reset_token"]
        user.refresh_from_db()
        assert user.is_verified is True
