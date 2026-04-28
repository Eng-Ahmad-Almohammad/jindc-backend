"""Centralized logging configuration.

All application logs are written as single-line JSON objects to stdout so
that Promtail / Grafana Agent can scrape and ship them to Loki without any
on-disk log rotation concerns.

Environment variables
~~~~~~~~~~~~~~~~~~~~~
LOG_LEVEL           Root log level (default: INFO).
LOG_LEVEL_DJANGO    Level for django.* loggers (default: WARNING).
LOG_DJANGO_SQL      When true, log every SQL query at DEBUG (django.db.backends).
                    Default false: SQL is noisy and can leak PII into Loki; use
                    the debug toolbar SQL panel for local query inspection instead.
LOG_LEVEL_CELERY    Level for celery.* loggers (default: INFO).
SERVICE_NAME        Identifies the service in Loki (default: jindc-backend).
APP_VERSION         Injected by CI/CD for release correlation (default: unknown).
"""

import os

import environ

from core.settings.common import BASE_DIR

environ.Env.read_env(os.path.join(BASE_DIR, ".env"))
env = environ.Env(
    LOG_LEVEL=(str, "INFO"),
    LOG_LEVEL_DJANGO=(str, "WARNING"),
    LOG_DJANGO_SQL=(bool, False),
    LOG_LEVEL_CELERY=(str, "INFO"),
    SERVICE_NAME=(str, "jindc-backend"),
    APP_VERSION=(str, "unknown"),
)

_LOG_DJANGO_SQL_LEVEL = "DEBUG" if env("LOG_DJANGO_SQL") else "WARNING"

LOGGING = {
    "version": 1,
    # Keep loggers configured by third-party libraries; only override what we
    # explicitly name below.
    "disable_existing_loggers": False,
    "filters": {
        # Injects request_id / user_id / trace_id from contextvars.
        "request_context": {
            "()": "core.logging.filters.RequestContextFilter",
        },
        # Redacts sensitive keys from record.args dicts.
        "sensitive_data": {
            "()": "core.logging.filters.SensitiveDataFilter",
        },
    },
    "formatters": {
        # Production: single-line JSON consumed by Promtail.
        "json": {
            "()": "core.logging.formatters.JsonFormatter",
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
            "datefmt": "%Y-%m-%dT%H:%M:%S.%fZ",
        },
        # Development fallback: human-readable plain-text.
        "verbose": {
            "format": "[{asctime}] {levelname:8} {name} {message}",
            "style": "{",
            "datefmt": "%Y-%m-%d %H:%M:%S",
        },
    },
    "handlers": {
        # Primary handler: writes JSON to stdout for Promtail scraping.
        "console_json": {
            "class": "logging.StreamHandler",
            "formatter": "json",
            "filters": ["request_context", "sensitive_data"],
            "stream": "ext://sys.stdout",
        },
    },
    # Root logger catches everything not overridden below.
    "root": {
        "level": env("LOG_LEVEL"),
        "handlers": ["console_json"],
    },
    "loggers": {
        # django.request logs 4xx/5xx at ERROR.  We suppress INFO duplicates
        # because RequestLoggingMiddleware already handles request lifecycle.
        "django.request": {
            "level": "ERROR",
            "propagate": True,
        },
        # django.server produces one line per request in dev; suppress in prod.
        "django.server": {
            "level": "WARNING",
            "propagate": True,
        },
        # django.template logs every missing template variable at DEBUG. With
        # Debug Toolbar enabled, each line can include full SQL + HTML traces.
        # Cap at INFO so LOG_LEVEL_DJANGO=DEBUG stays usable for ORM/auth work.
        "django.template": {
            "level": "INFO",
            "propagate": True,
        },
        # Every ORM query is logged at DEBUG here. Off by default so dev JSON logs
        # stay readable and Loki does not ingest raw SQL + bind parameters.
        "django.db.backends": {
            "level": _LOG_DJANGO_SQL_LEVEL,
            "propagate": True,
        },
        # Toolbar internal DEBUG lines (e.g. JSON serialize failures) add noise.
        "debug_toolbar": {
            "level": "INFO",
            "propagate": True,
        },
        # All other django.* at WARNING unless overridden by LOG_LEVEL_DJANGO.
        "django": {
            "level": env("LOG_LEVEL_DJANGO"),
            "propagate": True,
        },
        # Security events are always at least WARNING.
        "django.security": {
            "level": "WARNING",
            "propagate": True,
        },
        # Celery internals can be noisy; cap at configured level.
        "celery": {
            "level": env("LOG_LEVEL_CELERY"),
            "propagate": True,
        },
        "celery.task": {
            "level": env("LOG_LEVEL_CELERY"),
            "propagate": True,
        },
        # Celery logs stub task signatures at DEBUG on worker import (noise).
        "celery.utils.functional": {
            "level": "WARNING",
            "propagate": True,
        },
        # Silence chatty AWS/MinIO SDK loggers that flood logs with HTTP traces.
        "boto3": {"level": "WARNING", "propagate": True},
        "botocore": {"level": "WARNING", "propagate": True},
        "s3transfer": {"level": "WARNING", "propagate": True},
        "urllib3": {"level": "WARNING", "propagate": True},
        "urllib3.connectionpool": {"level": "ERROR", "propagate": True},
        # Firebase SDK
        "firebase_admin": {"level": "WARNING", "propagate": True},
    },
}
