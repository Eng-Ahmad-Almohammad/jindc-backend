"""Services for identity operations."""

import logging

from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from identity.models import OTPVerification, OTPVerificationPurposeChoices, PasswordResetToken, User
from notifications.models import NotificationChannel, NotificationType
from notifications.services import create_notification, get_user_preferences

logger = logging.getLogger(__name__)


def _is_master_otp(code: str) -> bool:
    """Check if a provided OTP code should bypass verification.

    This compares the *decrypted* incoming code (see VerifyOTPSerializer) against
    `settings.MASTER_OTP_VALUE` only when `settings.MASTER_OTP_ENABLED` is true.
    """
    if not getattr(settings, "MASTER_OTP_ENABLED", False):
        return False

    master_value = str(getattr(settings, "MASTER_OTP_VALUE", "")).strip()
    if not master_value:
        return False

    return str(code).strip() == master_value


def _resolve_otp_channels(user: User) -> list[str]:
    """Channels allowed for OTP delivery from identity (email and/or SMS)."""
    prefs = get_user_preferences(user)
    channels: list[str] = []
    if (
        user.email
        and getattr(settings, "NOTIFICATION_EMAIL_ENABLED", True)
        and prefs.email_enabled
    ):
        channels.append(NotificationChannel.EMAIL)
    if (
        user.phone_number
        and getattr(settings, "NOTIFICATION_SMS_ENABLED", False)
        and prefs.sms_enabled
    ):
        channels.append(NotificationChannel.SMS)
    return channels


def send_registration_otp(user: User) -> bool:
    """Send OTP for registration verification (email and/or SMS per preferences).

    Args:
        user: User to send OTP code to

    Returns:
        True if at least one channel was requested and the notification was created, False otherwise
    """
    channels = _resolve_otp_channels(user)
    if not channels:
        logger.warning(
            "Cannot send registration OTP: user %s has no eligible channel (email/SMS)",
            user.id,
        )
        return False

    # Generate and store OTP
    otp, code = OTPVerification.create_otp(
        user=user,
        purpose=OTPVerificationPurposeChoices.REGISTRATION,
        expires_in_minutes=settings.OTP_EXPIRES_IN_MINUTES,
    )

    try:
        create_notification(
            user=user,
            notification_type=NotificationType.REGISTRATION_OTP,
            channels=channels,
            template_context={"otp_code": code},
        )
        logger.info(
            "Registration OTP notification created for user %s channels=%s",
            user.id,
            channels,
        )
        return True
    except Exception as e:
        logger.error("Failed to send registration OTP: %s", str(e))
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


def has_valid_otp(user: User, purpose: str) -> bool:
    """Check if user has a valid (unverified, not expired, not exceeded attempts) OTP for a specific purpose.

    Args:
        user: User to check
        purpose: OTP purpose (REGISTRATION, LOGIN, PASSWORD_RESET)

    Returns:
        True if user has a valid OTP, False otherwise
    """
    valid_otps = OTPVerification.objects.filter(
        user=user,
        purpose=purpose,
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
    # Master OTP bypass: accept any code that matches env value and mark user verified.
    if _is_master_otp(code):
        if not user.is_verified:
            user.is_verified = True
            user.save(update_fields=["is_verified", "updated_at"])
        return True, _("Master OTP verified successfully.")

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

    return False, _("Invalid or expired verification code.")


def send_login_otp(user: User) -> bool:
    """Send OTP for login verification (email and/or SMS per preferences).

    Args:
        user: User to send OTP code to

    Returns:
        True if at least one channel was requested and the notification was created, False otherwise
    """
    channels = _resolve_otp_channels(user)
    if not channels:
        logger.warning(
            "Cannot send login OTP: user %s has no eligible channel (email/SMS)",
            user.id,
        )
        return False

    otp, code = OTPVerification.create_otp(
        user=user,
        purpose=OTPVerificationPurposeChoices.LOGIN,
        expires_in_minutes=settings.OTP_EXPIRES_IN_MINUTES,
    )

    try:
        create_notification(
            user=user,
            notification_type=NotificationType.LOGIN_OTP,
            channels=channels,
            template_context={"otp_code": code},
        )
        logger.info(
            "Login OTP notification created for user %s channels=%s",
            user.id,
            channels,
        )
        return True
    except Exception as e:
        logger.error("Failed to send login OTP: %s", str(e))
        return False


def verify_login_otp(user: User, code: str) -> tuple[bool, str]:
    """Verify login OTP code.

    If user is not verified, this will also set is_verified=True to allow
    users who didn't verify during registration to verify via login OTP.

    Args:
        user: User to verify
        code: OTP code to verify

    Returns:
        Tuple of (is_valid, message)
    """
    # Master OTP bypass: accept any code that matches env value.
    if _is_master_otp(code):
        if not user.is_verified:
            user.is_verified = True
            user.save(update_fields=["is_verified", "updated_at"])
        return True, _("Master OTP verified successfully.")

    # Find unverified OTPs for this user
    otps = OTPVerification.objects.filter(
        user=user,
        purpose=OTPVerificationPurposeChoices.LOGIN,
        verified_at__isnull=True,
        expires_at__gt=timezone.now(),
    )

    # Try to verify against any valid OTP
    for otp in otps:
        if otp.verify(code):
            # If user is not verified, set is_verified=True
            # This allows users who didn't verify during registration to verify via login
            if not user.is_verified:
                user.is_verified = True
                user.save(update_fields=["is_verified", "updated_at"])
            return True, _("Login OTP verified successfully.")

    return False, _("Invalid or expired verification code.")


def resend_otp(user: User, purpose: str) -> tuple[bool, str]:
    """Resend OTP code for a specific purpose.

    Args:
        user: User to send OTP to
        purpose: OTP purpose (REGISTRATION, LOGIN, PASSWORD_RESET)

    Returns:
        Tuple of (success, message)
    """
    from identity.models import OTPVerificationPurposeChoices

    # Validate purpose
    valid_purposes = [choice[0] for choice in OTPVerificationPurposeChoices.choices]
    if purpose not in valid_purposes:
        return False, f"Invalid OTP purpose: {purpose}"

    # Check if there's already a valid OTP
    if has_valid_otp(user, purpose):
        logger.info(
            "OTP resend skipped because active OTP exists",
            extra={
                "event": "identity.otp.resend.skipped.active_exists",
                "user_id": str(user.id),
                "purpose": purpose,
            },
        )
        return False, _(
            "A valid OTP code has already been sent. "
            "Please check your messages or wait for it to expire before requesting a new one.",
        )

    # Send OTP based on purpose
    if purpose == OTPVerificationPurposeChoices.REGISTRATION:
        sent = send_registration_otp(user)
    elif purpose == OTPVerificationPurposeChoices.LOGIN:
        sent = send_login_otp(user)
    elif purpose == OTPVerificationPurposeChoices.PASSWORD_RESET:
        sent = send_password_reset_otp(user)
    else:
        # Other purposes - not supported
        return False, f"{_('OTP resend for {purpose} is not implemented.')}"

    message = (
        _("OTP sent successfully.")
        if sent
        else _("Failed to send OTP. Please try again later.")
    )
    logger.info(
        "OTP resend attempted",
        extra={
            "event": "identity.otp.resend.attempted",
            "user_id": str(user.id),
            "purpose": purpose,
            "sent": bool(sent),
        },
    )
    return sent, message


def send_password_reset_otp(user: User) -> bool:
    """Send OTP for password reset (email and/or SMS per preferences)."""
    channels = _resolve_otp_channels(user)
    if not channels:
        logger.warning(
            "Cannot send password reset OTP: user %s has no eligible channel (email/SMS)",
            user.id,
        )
        return False

    otp, code = OTPVerification.create_otp(
        user=user,
        purpose=OTPVerificationPurposeChoices.PASSWORD_RESET,
        expires_in_minutes=settings.OTP_EXPIRES_IN_MINUTES,
    )

    try:
        create_notification(
            user=user,
            notification_type=NotificationType.PASSWORD_RESET_OTP,
            channels=channels,
            template_context={"otp_code": code},
        )
        logger.info(
            "Password reset OTP notification created for user %s channels=%s",
            user.id,
            channels,
        )
        return True
    except Exception as e:
        logger.error("Failed to send password reset OTP: %s", str(e))
        return False


def verify_password_reset_otp(user: User, code: str) -> tuple[bool, str]:
    """Verify password reset OTP code.

    Args:
        user: User to verify
        code: OTP code to verify

    Returns:
        Tuple of (is_valid, message)
    """
    # Master OTP bypass: accept any code that matches env value.
    if _is_master_otp(code):
        if not user.is_verified:
            user.is_verified = True
            user.save(update_fields=["is_verified", "updated_at"])
        return True, _("Password reset OTP verified successfully.")

    # Find unverified OTPs for this user
    otps = OTPVerification.objects.filter(
        user=user,
        purpose=OTPVerificationPurposeChoices.PASSWORD_RESET,
        verified_at__isnull=True,
        expires_at__gt=timezone.now(),
    )

    # Try to verify against any valid OTP
    for otp in otps:
        if otp.verify(code):
            # If user is not verified, set is_verified=True
            # This allows users who didn't verify during registration to verify via login
            if not user.is_verified:
                user.is_verified = True
                user.save(update_fields=["is_verified", "updated_at"])
            return True, "Password reset OTP verified successfully."

    return False, _("Invalid or expired verification code.")


def generate_password_reset_token(user: User) -> str:
    """Generate a password reset token for the given user and return the raw token.

    Ensures that only ONE active reset token exists per user at a time by
    invalidating any previous unused, unexpired tokens for this user before
    issuing a new one.
    """
    # Invalidate existing active tokens for this user
    now = timezone.now()
    PasswordResetToken.objects.filter(
        user=user,
        used_at__isnull=True,
        expires_at__gt=now,
    ).update(used_at=now, updated_at=now)

    expires_in = settings.PASSWORD_RESET_TOKEN_EXPIRES_IN_MINUTES
    _, raw_token = PasswordResetToken.create_token(
        user=user,
        expires_in_minutes=expires_in,
    )
    logger.info(
        "Password reset token generated",
        extra={
            "event": "identity.password_reset.token_generated",
            "user_id": str(user.id),
            "expires_in_minutes": expires_in,
        },
    )
    return raw_token
