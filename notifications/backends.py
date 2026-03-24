"""Notification channel backends."""

from __future__ import annotations

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

from notifications.email_rendering import DISCLAIMER_AR, DISCLAIMER_EN, render_notification_email_html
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
