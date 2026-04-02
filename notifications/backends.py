"""Notification channel backends."""

from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

from notifications.email_rendering import DISCLAIMER_AR, DISCLAIMER_EN, render_notification_email_html
from notifications.models import Notification, NotificationType
from notifications.sms import send_sms

logger = logging.getLogger(__name__)


class NotificationBackend:
    """Base class for notification delivery backends."""

    def send(self: NotificationBackend, notification: Notification) -> bool:
        """Send notification through concrete backend."""
        raise NotImplementedError


class InAppBackend(NotificationBackend):
    """In-app notification backend.

    Notification is already persisted in DB, so delivery always succeeds.
    """

    def send(self: InAppBackend, notification: Notification) -> bool:
        """Send an in-app notification."""
        return bool(notification.id)


class EmailBackend(NotificationBackend):
    """Email notification backend using Django email settings.

    Sends a multipart email with a plain-text fallback and a styled HTML body.
    """

    def send(self: EmailBackend, notification: Notification) -> bool:
        """Send notification email to user."""
        user_email = notification.user.email
        if not user_email:
            logger.warning(
                "Skipping email notification %s because user has no email",
                notification.id,
            )
            return False

        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@example.com")
        subject = f"{notification.title_en} - {notification.title_ar}"

        plain_body = (
            f"{notification.message_en}\n\n"
            f"---\n\n"
            f"{notification.message_ar}\n\n"
            f"---\n\n"
            f"{DISCLAIMER_EN}\n\n"
            f"{DISCLAIMER_AR}"
        )

        html_body = render_notification_email_html(notification)

        msg = EmailMultiAlternatives(
            subject=subject,
            body=plain_body,
            from_email=from_email,
            to=[user_email],
        )
        msg.attach_alternative(html_body, "text/html")
        msg.send(fail_silently=False)
        return True


def _build_sms_body(notification: Notification) -> str:
    """Short single-language SMS body; avoid long bilingual DB copy."""
    meta = notification.metadata or {}
    if meta.get("sms_body"):
        return str(meta["sms_body"])[:640]

    otp_types = {
        NotificationType.REGISTRATION_OTP,
        NotificationType.LOGIN_OTP,
        NotificationType.PASSWORD_RESET_OTP,
    }
    if notification.notification_type in otp_types:
        code = meta.get("otp_code")
        if code:
            minutes = int(getattr(settings, "OTP_EXPIRES_IN_MINUTES", 10))
            return (
                f"Your verification code is {code}. "
                f"It expires in {minutes} minutes."
            )

    text = (notification.message_en or "").strip()
    return text[:640] if text else ""


class SMSBackend(NotificationBackend):
    """SMS notification backend (private SMS gateway via notifications.sms)."""

    def send(self: SMSBackend, notification: Notification) -> bool:
        """Send SMS notification to user."""
        user_phone = notification.user.phone_number
        if not user_phone:
            logger.warning(
                "Skipping SMS notification %s because user has no phone number",
                notification.id,
            )
            return False

        body = _build_sms_body(notification)
        if not body:
            logger.warning(
                "Skipping SMS notification %s: empty SMS body",
                notification.id,
            )
            return False

        if not getattr(settings, "NOTIFICATION_SMS_ENABLED", False):
            logger.warning(
                "Skipping SMS notification %s: NOTIFICATION_SMS_ENABLED is False",
                notification.id,
            )
            return False

        return send_sms(user_phone, body)
