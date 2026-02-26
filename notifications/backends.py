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
        subject = notification.title_en
        body = notification.message_en

        send_mail(
            subject=subject,
            message=body,
            from_email=from_email,
            recipient_list=[user_email],
            fail_silently=False,
        )
        return True
