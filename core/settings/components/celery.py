"""Celery settings for the core django project.

Uses Redis as broker and result backend.
"""

import os

import environ
from celery.schedules import crontab

from core.settings.common import BASE_DIR

environ.Env.read_env(os.path.join(BASE_DIR, ".env"))
env = environ.Env(
    REDIS_URL=(str, "redis://redis:6379/1"),
    CELERY_BROKER_URL=(str, "redis://redis:6379/0"),
    CELERY_RESULT_BACKEND=(str, "redis://redis:6379/0"),
)

# Celery Configuration Options
# https://docs.celeryq.dev/en/stable/userguide/configuration.html

CELERY_BROKER_URL = env("CELERY_BROKER_URL")
# Result backend: Not needed since we log everything to database
# Set to None to save Redis memory (results are stored in KPIRefreshJob model)
CELERY_RESULT_BACKEND = None

# Do not replace Django's root logger / dictConfig with Celery's plain-text
# worker formatter. Structured JSON logs (Loki) come from core.settings LOGGING.
CELERY_WORKER_HIJACK_ROOT_LOGGER = False

# Additional broker connection settings
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
CELERY_BROKER_CONNECTION_RETRY = True
CELERY_BROKER_CONNECTION_MAX_RETRIES = 10

# Timezone
CELERY_TIMEZONE = "Asia/Amman"
CELERY_ENABLE_UTC = True

# Task settings
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]

# Task execution settings
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60  # 30 minutes
CELERY_TASK_SOFT_TIME_LIMIT = 60 * 60  # 1 hour
CELERY_TASK_ACKS_LATE = True

# Result backend settings
CELERY_RESULT_EXPIRES = 3600  # 1 hour

# Worker settings
# OPTIMIZATION: Reduce prefetch multiplier for better load balancing
# With PREFETCH_MULTIPLIER=1, each worker only prefetches 1 task per worker process
# This ensures better distribution of tasks across multiple workers
# Higher values (like 4) can cause workers to hoard tasks, leaving other workers idle
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_WORKER_MAX_TASKS_PER_CHILD = 1000

# Celery Beat Schedule (Periodic Tasks)
# https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html

# Celery Beat schedule file location
# Use /tmp for Docker containers where the working directory may not be writable
CELERY_BEAT_SCHEDULE_FILENAME = os.getenv(
    "CELERY_BEAT_SCHEDULE_FILENAME",
    "/tmp/celerybeat-schedule",
)

# Beat schedule for periodic tasks
# Runs on the 1st of each month at 2 AM (Asia/Amman timezone)
# The task itself filters KPIs that need refresh (smart scheduling)
CELERY_BEAT_SCHEDULE = {
    "refresh-kpi-snapshots": {
        "task": "kpi.tasks.refresh_kpi_snapshots",
        "schedule": crontab(
            hour=2,
            minute=0,
        ),
    },
    "refresh-kpi-with-trends-cache": {
        "task": "kpi.tasks.refresh_kpi_with_trends_cache",
        "schedule": crontab(
            hour=4,
            minute=0,
        ),
    },
    "send-calendar-event-reminders": {
        "task": "calendar_events.tasks.send_calendar_event_reminders",
        "schedule": crontab(
            hour=8,
            minute=0,
        ),
    },
    "check-workflow-step-deadlines": {
        "task": "workflow.tasks.check_workflow_step_deadlines",
        "schedule": crontab(
            hour=8,
            minute=0,
        ),
    },
}
