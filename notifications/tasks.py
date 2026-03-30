"""Celery tasks for notification delivery."""

from __future__ import annotations

import logging

from celery import shared_task
from django.utils import timezone

from notifications.backends import EmailBackend, InAppBackend, SMSBackend
from notifications.models import Notification, NotificationChannel
from notifications.push import PushBackend

logger = logging.getLogger(__name__)


def get_channel_backends() -> dict[str, object]:
    """Return registry of currently implemented backends."""
    return {
        NotificationChannel.IN_APP: InAppBackend(),
        NotificationChannel.EMAIL: EmailBackend(),
        NotificationChannel.SMS: SMSBackend(),
        NotificationChannel.PUSH: PushBackend(),
    }


@shared_task(bind=True, max_retries=3, ignore_result=True)
def send_notification_async(self: object, notification_id: str) -> None:
    """Send one notification through all requested channels."""
    try:
        notification = Notification.objects.select_related("user").get(
            id=notification_id,
        )
    except Notification.DoesNotExist:
        logger.warning("Notification %s not found", notification_id)
        return

    backends = get_channel_backends()
    sent_channels: list[str] = list(notification.sent_channels or [])
    failed_channels: list[str] = list(notification.failed_channels or [])
    for channel in list(notification.channels or []):
        try:
            backend = backends.get(channel)
            if not backend:
                failed_channels.append(channel)
                logger.warning(
                    "No backend configured for channel %s on notification %s",
                    channel,
                    notification.id,
                )
                continue

            delivered = backend.send(notification)  # type: ignore[attr-defined]
            if delivered:
                sent_channels.append(channel)
            else:
                failed_channels.append(channel)
        except Exception as exc:  # noqa: BLE001
            failed_channels.append(channel)
            logger.error(
                "Failed to send notification %s via %s: %s",
                notification.id,
                channel,
                exc,
                exc_info=True,
            )

    notification.sent_channels = sorted(set(sent_channels))
    notification.failed_channels = sorted(set(failed_channels))
    notification.sent_at = timezone.now()
    notification.save(
        update_fields=["sent_channels", "failed_channels", "sent_at", "updated_at"],
    )


@shared_task(bind=True, max_retries=3, ignore_result=True)
def send_notification_batch_async(self: object, notification_ids: list[str]) -> None:
    """Send a batch of notifications."""
    for notification_id in notification_ids:
        send_notification_async.delay(notification_id)


@shared_task(bind=True, max_retries=3, ignore_result=True)
def send_topic_follow_notifications_async(
    self: object,
    content_type_id: int,
    object_id: str,
    notification_type: str,
    topic_ids: list[str],
) -> None:
    """Send notifications to topic followers when content is published.

    Args:
        self: The task instance
        content_type_id: ContentType ID of the published content object
        object_id: ID of the published content object
        notification_type: Notification type string
        topic_ids: List of topic IDs that should be notified
    """
    from django.contrib.contenttypes.models import ContentType

    from content.models import ContentNode
    from content.services import get_topic_followers
    from notifications.services import create_bulk_notifications

    try:
        content_type = ContentType.objects.get(id=content_type_id)
        content_object = content_type.get_object_for_this_type(id=object_id)
    except (ContentType.DoesNotExist, content_type.model_class().DoesNotExist):
        logger.warning(
            "Content object not found: content_type_id=%s, object_id=%s",
            content_type_id,
            object_id,
        )
        return

    # Get all unique followers across all topics
    all_followers: set[object] = set()
    for topic_id in topic_ids:
        try:
            topic = ContentNode.objects.get(id=topic_id, type="topic")
            followers = get_topic_followers(topic)
            all_followers.update(followers)
        except ContentNode.DoesNotExist:
            logger.warning("Topic not found: topic_id=%s", topic_id)
            continue
    if not all_followers:
        logger.debug("No followers found for topics: %s", topic_ids)
        return

    # Build template context with content info
    template_context = {
        "content_object": content_object,
        "topic_ids": topic_ids,
    }
    # Create bulk notifications
    create_bulk_notifications(
        users=list(all_followers),
        notification_type=notification_type,
        related_object=content_object,
        template_context=template_context,
    )

    logger.info(
        "Sent topic follow notifications: notification_type=%s, followers=%d, topics=%s",
        notification_type,
        len(all_followers),
        topic_ids,
    )
