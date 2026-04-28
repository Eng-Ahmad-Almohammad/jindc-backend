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
        logger.warning(
            "Notification delivery skipped: notification not found",
            extra={
                "event": "notifications.delivery.skipped.not_found",
                "notification_id": str(notification_id),
            },
        )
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
                    "Notification delivery skipped: backend not configured",
                    extra={
                        "event": "notifications.delivery.channel_skipped.no_backend",
                        "notification_id": str(notification.id),
                        "channel": channel,
                    },
                )
                continue

            delivered = backend.send(notification)  # type: ignore[attr-defined]
            if delivered:
                sent_channels.append(channel)
                logger.info(
                    "Notification channel delivered",
                    extra={
                        "event": "notifications.delivery.channel_delivered",
                        "notification_id": str(notification.id),
                        "channel": channel,
                    },
                )
            else:
                failed_channels.append(channel)
                logger.warning(
                    "Notification channel delivery failed",
                    extra={
                        "event": "notifications.delivery.channel_failed",
                        "notification_id": str(notification.id),
                        "channel": channel,
                    },
                )
        except Exception as exc:  # noqa: BLE001
            failed_channels.append(channel)
            logger.exception(
                "Notification channel delivery raised exception",
                extra={
                    "event": "notifications.delivery.channel_failed.exception",
                    "notification_id": str(notification.id),
                    "channel": channel,
                },
            )

    notification.sent_channels = sorted(set(sent_channels))
    notification.failed_channels = sorted(set(failed_channels))
    notification.sent_at = timezone.now()
    notification.save(
        update_fields=["sent_channels", "failed_channels", "sent_at", "updated_at"],
    )
    logger.info(
        "Notification delivery completed",
        extra={
            "event": "notifications.delivery.completed",
            "notification_id": str(notification.id),
            "sent_channels_count": len(notification.sent_channels or []),
            "failed_channels_count": len(notification.failed_channels or []),
        },
    )


@shared_task(bind=True, max_retries=3, ignore_result=True)
def send_notification_batch_async(self: object, notification_ids: list[str]) -> None:
    """Send a batch of notifications."""
    logger.info(
        "Notification batch dispatch started",
        extra={
            "event": "notifications.delivery.batch.started",
            "batch_size": len(notification_ids),
        },
    )
    for notification_id in notification_ids:
        send_notification_async.delay(notification_id)
    logger.info(
        "Notification batch dispatch enqueued",
        extra={
            "event": "notifications.delivery.batch.enqueued",
            "batch_size": len(notification_ids),
        },
    )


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
            "Topic follow notifications skipped: content object not found",
            extra={
                "event": "notifications.topic_follow.skipped.content_not_found",
                "content_type_id": content_type_id,
                "object_id": str(object_id),
            },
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
            logger.warning(
                "Topic follow notifications skipped for missing topic",
                extra={
                    "event": "notifications.topic_follow.skipped.topic_not_found",
                    "topic_id": str(topic_id),
                },
            )
            continue
    if not all_followers:
        logger.info(
            "Topic follow notifications skipped: no followers found",
            extra={
                "event": "notifications.topic_follow.skipped.no_followers",
                "topics_count": len(topic_ids),
            },
        )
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
        "Topic follow notifications created",
        extra={
            "event": "notifications.topic_follow.created",
            "notification_type": notification_type,
            "followers_count": len(all_followers),
            "topics_count": len(topic_ids),
        },
    )
