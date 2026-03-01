"""Services for identity operations."""

import logging

from django.conf import settings
from django.utils import timezone

from identity.models import OTPVerification, OTPVerificationPurposeChoices, User
from notifications.models import NotificationChannel, NotificationType
from notifications.services import create_notification

logger = logging.getLogger(__name__)


def send_registration_otp(user: User) -> bool:
    """Send OTP code via email for registration verification.

    Args:
        user: User to send OTP code to

    Returns:
        True if email was sent successfully, False otherwise
    """
    if not user.email:
        logger.warning("Cannot send OTP: user %s has no email", user.id)
        return False

    # Generate and store OTP
    otp, code = OTPVerification.create_otp(
        user=user,
        purpose=OTPVerificationPurposeChoices.REGISTRATION,
        expires_in_minutes=settings.OTP_EXPIRES_IN_MINUTES,
    )

    # Send email OTP using template
    try:
        create_notification(
            user=user,
            notification_type=NotificationType.REGISTRATION_OTP,
            channels=[NotificationChannel.EMAIL],
            template_context={"otp_code": code},
        )
        logger.info("Registration OTP email sent to %s", user.email)
        return True
    except Exception as e:
        logger.error("Failed to send registration OTP email: %s", str(e))
        return False


def has_valid_registration_otp(user: User) -> bool:
    """Check if user has a valid (unverified, not expired, not exceeded attempts) OTP.

    Args:
        user: User to check

    Returns:
        True if user has a valid OTP, False otherwise
    """
    valid_otps = OTPVerification.objects.filter(
        user=user,
        purpose=OTPVerificationPurposeChoices.REGISTRATION,
        verified_at__isnull=True,
        expires_at__gt=timezone.now(),
    )

    # Check if any OTP is still valid (not exceeded attempts)
    return any(otp.is_valid() for otp in valid_otps)


def verify_registration_otp(user: User, code: str) -> tuple[bool, str]:
    """Verify registration OTP code.

    Args:
        user: User to verify
        code: OTP code to verify

    Returns:
        Tuple of (is_valid, message)
    """
    # Find unverified OTPs for this user
    otps = OTPVerification.objects.filter(
        user=user,
        purpose=OTPVerificationPurposeChoices.REGISTRATION,
        verified_at__isnull=True,
        expires_at__gt=timezone.now(),
    )

    # Try to verify against any valid OTP
    for otp in otps:
        if otp.verify(code):
            # Activate user
            user.is_verified = True
            user.save(update_fields=["is_verified", "updated_at"])
            return True, "Account verified and activated successfully."

    return False, "Invalid or expired verification code."
