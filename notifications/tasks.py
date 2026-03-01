"""Celery tasks for notification delivery."""

from __future__ import annotations

import logging

from celery import shared_task
from django.utils import timezone

from notifications.backends import EmailBackend, InAppBackend, SMSBackend
from notifications.models import Notification, NotificationChannel

logger = logging.getLogger(__name__)


def get_channel_backends() -> dict[str, object]:
    """Return registry of currently implemented backends."""
    return {
        NotificationChannel.IN_APP: InAppBackend(),
        NotificationChannel.EMAIL: EmailBackend(),
        NotificationChannel.SMS: SMSBackend(),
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
