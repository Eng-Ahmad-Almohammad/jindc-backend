"""Script to run Celery worker for ingest tasks."""

import os
import uuid

import django

from core.celery import app

if __name__ == "__main__":
    django.setup()

    # Generate unique hostname for this worker instance
    # This allows multiple workers to run on the same machine without conflicts
    # Format: celery@hostname-unique_id (e.g. celery@Ahmads-MBP-worker-abc123)  noqa: E800
    # If WORKER_HOSTNAME env var is set, use it (useful for Docker containers)
    # Otherwise, generate a unique ID
    worker_hostname = os.environ.get("WORKER_HOSTNAME")
    if not worker_hostname:
        # Generate unique identifier for this worker instance
        # This ensures each worker has a unique node name
        unique_id = str(uuid.uuid4())[:8]  # Use first 8 chars of UUID
        worker_hostname = f"worker-{unique_id}"

    log_level = (
        os.environ.get("CELERY_WORKER_LOG_LEVEL")
        or os.environ.get("LOG_LEVEL")
        or "INFO"
    ).upper()

    app.worker_main(
        [
            "worker",
            f"--loglevel={log_level}",
            "--queues=celery",  # Listen to default celery queue for KPI tasks
            f"--hostname={worker_hostname}@%h",  # %h = hostname, creates: worker-abc123@Ahmads-MBP
        ],
    )
