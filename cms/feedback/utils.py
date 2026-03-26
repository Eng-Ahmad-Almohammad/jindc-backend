"""Utility functions for feedback app."""

import logging
from typing import TYPE_CHECKING

from django.conf import settings
from django.core.mail import send_mail

if TYPE_CHECKING:
    from cms.feedback.models import Feedback

logger = logging.getLogger(__name__)


def send_feedback_reply_email(feedback: "Feedback") -> bool:
    """Notify feedback submitter when a reply is added.

    Args:
        feedback: The Feedback instance with a reply

    Returns:
        True if a notification/email was successfully queued or sent, False otherwise.
    """
    if not feedback.reply or not feedback.email:
        logger.warning(
            "Cannot send feedback reply email: missing reply or email for feedback %s",
            feedback.id,
        )
        return False

    try:
        # Prefer the notification system when the submitter is a registered identity user.
        # Feedback is public/anonymous, but we may still find a User by matching email.
        from identity.models import User
        from notifications.models import NotificationChannel, NotificationType
        from notifications.services import create_notification

        recipient_user = User.objects.filter(
            email__iexact=feedback.email,
            is_active=True,
        ).first()
        if recipient_user:
            create_notification(
                user=recipient_user,
                notification_type=NotificationType.FEEDBACK_REPLIED,
                channels=[NotificationChannel.EMAIL],
                related_object=feedback,
                template_context={"feedback": feedback},
                metadata={
                    "feedback_id": str(feedback.id),
                    "reference_number": feedback.reference_number,
                    "subject": feedback.subject,
                    "category": (
                        feedback.category.name_en if feedback.category else None
                    ),
                },
            )
            logger.info(
                "Queued feedback reply notification to user %s for feedback %s",
                recipient_user.id,
                feedback.reference_number,
            )
            return True

        # Email subject - simple format that works for both languages
        subject = f"Re: {feedback.reference_number} - {feedback.subject}"

        # Email body - include reply as-is without translation
        # Keep minimal structure that works for both English and Arabic
        message = f"""Dear {feedback.name},

Thank you for your feedback (Reference: {feedback.reference_number}).

{feedback.reply}

---
Reference: {feedback.reference_number}
Subject: {feedback.subject}
Category: {feedback.category.name_en}
Submitted: {feedback.created_at.strftime("%Y-%m-%d %H:%M:%S")}

Best regards,
Support Team
"""

        # Get sender email from settings or use default
        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@example.com")

        # Send email
        send_mail(
            subject=subject,
            message=message,
            from_email=from_email,
            recipient_list=[feedback.email],
            fail_silently=False,
        )

        logger.info(
            "Feedback reply email sent successfully to %s for feedback %s",
            feedback.email,
            feedback.reference_number,
        )
        return True

    except Exception as exc:
        logger.error(
            "Failed to send feedback reply email to %s for feedback %s: %s",
            feedback.email,
            feedback.reference_number,
            str(exc),
            exc_info=True,
        )
        return False
