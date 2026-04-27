"""Logging filters: request-context injection and sensitive-data redaction."""

import logging
from contextvars import ContextVar
from typing import Any

# ---------------------------------------------------------------------------
# Per-request / per-task context stored in contextvars.
# ContextVars are safe in both sync Django (each request runs in a thread
# that gets a fresh context copy) and async code.
# ---------------------------------------------------------------------------

_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
_user_id: ContextVar[str | None] = ContextVar("user_id", default=None)
_trace_id: ContextVar[str | None] = ContextVar("trace_id", default=None)


# Public helpers used by middleware and Celery signals -----------------------


def get_request_id() -> str | None:
    """Return the current request / task correlation ID."""
    return _request_id.get()


def set_request_id(value: str | None) -> None:
    """Set the current request / task correlation ID."""
    _request_id.set(value)


def get_user_id() -> str | None:
    """Return the authenticated user's PK for the current context."""
    return _user_id.get()


def set_user_id(value: str | None) -> None:
    """Set the authenticated user's PK for the current context."""
    _user_id.set(value)


def get_trace_id() -> str | None:
    """Return the OpenTelemetry trace ID for the current context (if any)."""
    return _trace_id.get()


def set_trace_id(value: str | None) -> None:
    """Set the OpenTelemetry trace ID for the current context."""
    _trace_id.set(value)


# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------


class RequestContextFilter(logging.Filter):
    """Inject correlation fields from context into every LogRecord.

    Reads ``request_id``, ``user_id``, and ``trace_id`` from contextvars and
    attaches them to the record so the JSON formatter can include them without
    callers needing to pass ``extra={...}`` everywhere.
    """

    def filter(
        self: "RequestContextFilter",
        record: logging.LogRecord,
    ) -> bool:  # noqa: A003
        """Attach context variables to the log record."""
        record.request_id = _request_id.get()
        record.user_id = _user_id.get()
        record.trace_id = _trace_id.get()
        return True


# ---------------------------------------------------------------------------
# Sensitive-data redaction
# ---------------------------------------------------------------------------

_REDACT_KEYS: frozenset[str] = frozenset(
    {
        "password",
        "password1",
        "password2",
        "new_password",
        "old_password",
        "current_password",
        "token",
        "access_token",
        "refresh_token",
        "id_token",
        "secret",
        "api_key",
        "apikey",
        "otp",
        "otp_code",
        "authorization",
        "x-api-key",
        "cookie",
        "set-cookie",
        "private_key",
        "rsa_private_key",
        "national_id",
        "phone",
        "phone_number",
    },
)

_REDACTED = "***REDACTED***"


def redact(data: Any, _depth: int = 0) -> Any:
    """Recursively replace sensitive keys in a dict/list structure.

    Safe to call on any value; non-dict/list values are returned unchanged.
    Depth is capped at 6 to prevent accidental infinite recursion on
    self-referential structures.
    """
    if _depth > 6:
        return data
    if isinstance(data, dict):
        return {
            k: _REDACTED if k.lower() in _REDACT_KEYS else redact(v, _depth + 1)
            for k, v in data.items()
        }
    if isinstance(data, (list, tuple)):
        return type(data)(redact(item, _depth + 1) for item in data)
    return data


class SensitiveDataFilter(logging.Filter):
    """Strip sensitive values from LogRecord args before they are serialized.

    Only ``record.args`` is mutated; the formatted ``record.msg`` string is
    not altered (it should not contain raw secrets in the first place).
    """

    def filter(
        self: "SensitiveDataFilter",
        record: logging.LogRecord,
    ) -> bool:  # noqa: A003
        """Redact sensitive fields from the log record args."""
        if isinstance(record.args, dict):
            record.args = redact(record.args)
        return True
