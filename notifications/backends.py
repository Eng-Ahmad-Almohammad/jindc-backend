"""Notification channel backends."""

from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import send_mail

from notifications.models import Notification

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
    """Email notification backend using Django email settings."""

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
        # Use English title for subject (or could use bilingual)
        subject = f"{notification.title_en} - {notification.title_ar}"

        # Disclaimer in both languages
        disclaimer_en = (
            "If you received this message by mistake and you are not the intended "
            "recipient, please ignore it and do not use its content, and we apologize "
            "for any inconvenience that may have occurred."
        )
        disclaimer_ar = (
            "في حال وصلتك هذه الرسالة عن طريق الخطأ ولم تكن أنت المقصود بها، "
            "نرجو التكرم بتجاهلها وعدم استخدام محتواها، ونعتذر عن أي إزعاج قد يكون حصل"
        )

        # Combine both languages in the email body
        # Format: English first, then Arabic, with clear separation
        body = (
            f"{notification.message_en}\n\n"
            f"---\n\n"
            f"{notification.message_ar}\n\n"
            f"---\n\n"
            f"{disclaimer_en}\n\n"
            f"{disclaimer_ar}"
        )

        send_mail(
            subject=subject,
            message=body,
            from_email=from_email,
            recipient_list=[user_email],
            fail_silently=False,
        )
        return True


class SMSBackend(NotificationBackend):
    """SMS notification backend.

    TODO: Integrate with your SMS provider (Twilio, AWS SNS, etc.)
    For now, this is a placeholder that logs the SMS.
    """

    def send(self: SMSBackend, notification: Notification) -> bool:
        """Send SMS notification to user."""
        user_phone = notification.user.phone_number
        if not user_phone:
            logger.warning(
                "Skipping SMS notification %s because user has no phone number",
                notification.id,
            )
            return False

        # TODO: Replace with actual SMS provider integration
        # Example with Twilio:
        # from twilio.rest import Client
        # client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
        # client.messages.create(
        #     body=notification.message_en,
        #     from_=settings.TWILIO_PHONE_NUMBER,
        #     to=user_phone
        # )

        logger.info(
            "SMS notification sent to %s: %s",
            user_phone,
            notification.message_en[:50],
        )
        return True
