"""Audit snapshot and diff utilities.

Provides helpers to capture model state before/after mutations and
compute changed-only diffs for the centralized audit trail.
"""

from __future__ import annotations

import datetime
import decimal
import logging
import uuid
from typing import Any

from django.db import models
from django.db.models.fields.files import FieldFile

MAX_STRING_LENGTH = 10_000

SENSITIVE_FIELD_NAMES = frozenset(
    {
        "password",
        "token",
        "secret",
        "rsa_private_key",
        "access_key",
        "secret_key",
        "refresh_token",
        "access_token",
        "api_key",
    },
)

SENSITIVE_SUBSTRINGS = ("password", "token", "secret")

BASE_EXCLUDED_FIELDS = frozenset(
    {
        "created_at",
        "updated_at",
    },
)

logger = logging.getLogger(__name__)


def _is_sensitive(field_name: str) -> bool:
    if field_name in SENSITIVE_FIELD_NAMES:
        return True
    lower = field_name.lower()
    return any(sub in lower for sub in SENSITIVE_SUBSTRINGS)


def serialize_for_audit(value: Any) -> Any:
    """Convert a Python/Django value to a JSON-safe representation."""
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        if len(value) > MAX_STRING_LENGTH:
            return value[:MAX_STRING_LENGTH] + "…[truncated]"
        return value
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, decimal.Decimal):
        return str(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, FieldFile):
        return value.name if value.name else None
    if isinstance(value, (list, tuple)):
        return [serialize_for_audit(item) for item in value]
    if isinstance(value, dict):
        return {str(k): serialize_for_audit(v) for k, v in value.items()}
    return str(value)


def build_audit_snapshot(
    instance: models.Model,
    *,
    fields: list[str] | None = None,
    exclude: set[str] | None = None,
) -> dict[str, Any]:
    """Build a JSON-safe dict of an instance's field values.

    Parameters
    ----------
    instance:
        The Django model instance to snapshot.
    fields:
        If provided, only these field names are included.
    exclude:
        Additional field names to exclude (on top of base exclusions
        and sensitive field filtering).
    """
    try:
        all_exclude = set(BASE_EXCLUDED_FIELDS)
        if exclude:
            all_exclude |= exclude

        concrete_fields = {f.attname for f in instance._meta.concrete_fields}

        snapshot: dict[str, Any] = {}
        target_fields = (
            fields if fields is not None else sorted(concrete_fields - all_exclude)
        )

        for name in target_fields:
            if name in all_exclude:
                continue
            if _is_sensitive(name):
                continue
            if name not in concrete_fields:
                continue
            raw_value = getattr(instance, name, None)
            snapshot[name] = serialize_for_audit(raw_value)

        return snapshot
    except Exception:
        logger.exception(
            "Failed to build audit snapshot",
            extra={
                "event": "audit.snapshot.build.failed",
                "model": instance.__class__.__name__,
            },
        )
        return {}


def diff_snapshots(
    before: dict[str, Any],
    after: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return only the keys that differ between two snapshots.

    Returns
    -------
    tuple[dict, dict]
        (data_before, data_after) containing only changed keys.
    """
    try:
        data_before: dict[str, Any] = {}
        data_after: dict[str, Any] = {}

        all_keys = set(before) | set(after)
        for key in sorted(all_keys):
            old_val = before.get(key)
            new_val = after.get(key)
            if old_val != new_val:
                data_before[key] = old_val
                data_after[key] = new_val

        return data_before, data_after
    except Exception:
        logger.exception(
            "Failed to diff audit snapshots",
            extra={
                "event": "audit.snapshot.diff.failed",
                "before_keys_count": len(before),
                "after_keys_count": len(after),
            },
        )
        return {}, {}
