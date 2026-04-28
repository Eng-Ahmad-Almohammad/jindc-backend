"""JSON log formatter for structured logging."""

import logging
import os
from datetime import datetime, timezone
from typing import Any

from pythonjsonlogger import jsonlogger


class JsonFormatter(jsonlogger.JsonFormatter):
    """Extend pythonjsonlogger with service-level metadata and key renaming.

    Renames several noisy LogRecord fields to the canonical schema names
    defined in ``core.logging`` and injects ``service``, ``env``, and
    ``version`` into every log record so Loki/Grafana filters work without
    relying on Promtail relabelling alone.
    """

    # Read at class-load time so we pay zero per-record overhead.
    _SERVICE = os.environ.get("SERVICE_NAME", "jindc-backend")
    _ENV = os.environ.get("DJANGO_ENV", "development")
    _VERSION = os.environ.get("APP_VERSION", "unknown")

    def formatTime(
        self: "JsonFormatter",
        record: logging.LogRecord,
        datefmt: str | None = None,
    ) -> str:
        """Return UTC ISO-8601 time with microseconds.

        The stock ``logging.Formatter`` path does not apply ``%f`` correctly
        when ``record.created`` is rendered via ``time.localtime()`` (no
        sub-second fields), which produced broken values like ``20:22:37.fZ``.
        """
        dt = datetime.fromtimestamp(record.created, tz=timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

    def add_fields(
        self: "JsonFormatter",
        log_record: dict[str, Any],
        record: logging.LogRecord,
        message_dict: dict[str, Any],
    ) -> None:
        """Populate canonical fields and remove/rename legacy ones."""
        super().add_fields(log_record, record, message_dict)

        # Rename to canonical schema keys
        if "levelname" in log_record:
            log_record["level"] = log_record.pop("levelname")
        if "asctime" in log_record:
            log_record["timestamp"] = log_record.pop("asctime")
        if "name" in log_record:
            log_record["logger"] = log_record.pop("name")

        # Service-level context (constant per process)
        log_record.setdefault("service", self._SERVICE)
        log_record.setdefault("env", self._ENV)
        log_record.setdefault("version", self._VERSION)
