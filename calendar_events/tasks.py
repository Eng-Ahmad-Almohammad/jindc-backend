"""Celery tasks for calendar event file management and reminders."""

import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone as dj_timezone

from calendar_events.models import CalendarEventReminder, ReminderOffsetChoices
from calendar_events.utils import generate_occurrences
from storage_utils.backends import ProxiedS3MediaStorage
from storage_utils.utils import delete_file_from_storage as delete_file

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="calendar_events.tasks.delete_file_from_storage",
    ignore_result=True,
    max_retries=3,
)
def delete_file_from_storage(self: "delete_file_from_storage", file_path: str) -> None:
    """Delete a file from MinIO storage.

    Args:
        self: The Celery task instance.
        file_path: The path of the file to delete in storage.
    """
    try:
        delete_file(file_path, ProxiedS3MediaStorage)
        logger.info(
            "Calendar event file deleted from storage",
            extra={
                "event": "calendar_events.file.deleted",
                "file_path": file_path,
            },
        )
    except Exception as exc:
        logger.error(
            "Error deleting calendar event file from storage",
            extra={
                "event": "calendar_events.file.delete_failed",
                "file_path": file_path,
            },
            exc_info=True,
        )
        # Retry the task if it fails
        raise self.retry(exc=exc, countdown=60)  # Retry after 60 seconds


@shared_task(
    name="calendar_events.tasks.send_calendar_event_reminders",
    ignore_result=True,
)
def send_calendar_event_reminders() -> None:
    """Send calendar event reminders (email + in-app) for citizens who opted in.

    Runs daily (e.g. 8:00 AM). For each reminder:
    - one_day_before: send if the event has an occurrence tomorrow
    - one_week_before: send if the event has an occurrence in 7 days

    Creates a notification per (user, event, occurrence) and triggers delivery.
    """
    from notifications.models import NotificationType
    from notifications.services import create_notification

    local_now = dj_timezone.localtime(dj_timezone.now())
    now = local_now.replace(hour=0, minute=0, second=0, microsecond=0)

    reminders = CalendarEventReminder.objects.select_related(
        "user",
        "calendar_event",
    ).all()
    logger.info(
        "Calendar event reminder dispatch started",
        extra={
            "event": "calendar_events.reminder.dispatch.started",
            "reminders_count": reminders.count(),
        },
    )

    sent_count = 0
    for reminder in reminders:
        event = reminder.calendar_event
        if reminder.reminder_offset == ReminderOffsetChoices.ONE_DAY_BEFORE:
            target_date = now + timedelta(days=1)
        else:
            target_date = now + timedelta(days=7)

        from_date = target_date
        to_date = target_date + timedelta(days=1)
        occurrences = generate_occurrences(event, from_date=from_date, to_date=to_date)
        for occ in occurrences:
            create_notification(
                user=reminder.user,
                notification_type=NotificationType.CALENDAR_EVENT_REMINDER,
                related_object=event,
                template_context={
                    "event": event,
                    "occurrence_date": occ["occurrence_date"],
                },
            )
            sent_count += 1

    logger.info(
        "Calendar event reminder dispatch completed",
        extra={
            "event": "calendar_events.reminder.dispatch.completed",
            "sent_count": sent_count,
        },
    )
