"""Script to run Celery Beat scheduler for periodic tasks."""

import os

import django

from core.celery import app

if __name__ == "__main__":
    django.setup()

    # Use /tmp for Docker containers where the working directory may not be writable
    schedule_file = os.getenv(
        "CELERY_BEAT_SCHEDULE_FILENAME",
        "/tmp/celerybeat-schedule",
    )
    log_level = (
        os.environ.get("CELERY_BEAT_LOG_LEVEL") or os.environ.get("LOG_LEVEL") or "INFO"
    ).upper()

    app.start(["beat", f"--loglevel={log_level}", f"--schedule={schedule_file}"])
