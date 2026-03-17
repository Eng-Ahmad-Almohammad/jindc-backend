"""Notification settings for the core django project."""

import os

import environ

from core.settings.common import BASE_DIR

environ.Env.read_env(os.path.join(BASE_DIR, ".env"))
env = environ.Env(
    NOTIFICATION_EMAIL_ENABLED=(bool, True),
    NOTIFICATION_IN_APP_ENABLED=(bool, True),
    NOTIFICATION_SMS_ENABLED=(bool, False),
    NOTIFICATION_PUSH_ENABLED=(bool, False),
    NOTIFICATION_PREFERENCES_CACHE_TIMEOUT=(int, 300),
    NOTIFICATION_BATCH_SIZE=(int, 10),
)

NOTIFICATION_EMAIL_ENABLED = env("NOTIFICATION_EMAIL_ENABLED")
NOTIFICATION_IN_APP_ENABLED = env("NOTIFICATION_IN_APP_ENABLED")
NOTIFICATION_SMS_ENABLED = env("NOTIFICATION_SMS_ENABLED")
NOTIFICATION_PUSH_ENABLED = env("NOTIFICATION_PUSH_ENABLED")
NOTIFICATION_PREFERENCES_CACHE_TIMEOUT = env("NOTIFICATION_PREFERENCES_CACHE_TIMEOUT")
NOTIFICATION_BATCH_SIZE = env("NOTIFICATION_BATCH_SIZE")

NOTIFICATION_DEFAULT_CHANNELS = {
    "workflow_submitted": ["in_app", "email"],
    "workflow_ready_for_review": ["in_app", "email"],
    "workflow_assigned": ["in_app", "email"],
    "workflow_approved": ["in_app", "email"],
    "workflow_rejected": ["in_app", "email"],
    "workflow_cancelled": ["in_app", "email"],
    "workflow_returned": ["in_app", "email"],
    "workflow_status_change": ["in_app", "email"],
    "feedback_received": ["in_app", "email"],
    "topic_updated": ["in_app", "email"],
    "topic_section_updated": ["in_app", "email"],
    "topic_folder_updated": ["in_app", "email"],
    "topic_dataset_updated": ["in_app", "email"],
    "topic_kpi_updated": ["in_app", "email"],
    "topic_kpi_trends_updated": ["in_app", "email"],
    "topic_dashboard_updated": ["in_app", "email"],
    "topic_calendar_event_updated": ["in_app", "email"],
    "calendar_event_reminder": ["in_app", "email"],
}
