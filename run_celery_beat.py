"""Script to run Celery Beat scheduler for periodic tasks."""

import os

from core.celery import app

if __name__ == "__main__":
    # Use /tmp for Docker containers where the working directory may not be writable
    schedule_file = os.getenv(
        "CELERY_BEAT_SCHEDULE_FILENAME",
        "/tmp/celerybeat-schedule",
    )
    app.start(["beat", "--loglevel=DEBUG", f"--schedule={schedule_file}"])
