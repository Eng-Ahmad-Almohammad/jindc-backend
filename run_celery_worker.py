"""Script to run Celery worker for ingest tasks."""

import os
import uuid

from core.celery import app

if __name__ == "__main__":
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

    app.worker_main(
        [
            "worker",
            "--loglevel=DEBUG",
            "--queues=celery",  # Listen to default celery queue for KPI tasks
            f"--hostname={worker_hostname}@%h",  # %h = hostname, creates: worker-abc123@Ahmads-MBP
        ],
    )
