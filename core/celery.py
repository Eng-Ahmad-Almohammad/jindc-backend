"""Celery configuration for the Django project."""

import os

from celery import Celery
from celery.signals import setup_logging

# Set the default Django settings module for the 'celery' program.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")

app = Celery("jindc")

# Using a string here means the worker doesn't have to serialize
# the configuration object to child processes.
# - namespace='CELERY' means all celery-related configuration keys
#   should have a `CELERY_` prefix.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Load task modules from all registered Django apps.
app.autodiscover_tasks()


def _use_django_logging_config(**kwargs: object) -> None:
    """Tell Celery not to install its own logging handlers.

    Without this, the worker prints the classic ``[time: LEVEL/Process]`` lines
    while Django's JSON ``LOGGING`` only applies to some loggers. Connecting
    with ``weak=False`` skips Celery's default setup so Django's dictConfig
    (stdout JSON, filters, correlation IDs) owns the whole process.
    """
    return


setup_logging.connect(_use_django_logging_config, weak=False)

# Wire up structured logging signals so every Celery task automatically gets
# a request_id in its log context and emits start/complete/failure events.
import core.logging.celery_signals  # noqa: E402, F401


@app.task(bind=True, ignore_result=True)
def debug_task(self: "debug_task") -> None:
    """Debug task for testing Celery setup."""
    print(f"Request: {self.request!r}")
