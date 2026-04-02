"""Utility helpers for the audit app."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from rest_framework.request import Request

from audit.models import (
    AUDIT_LOG_GOVERNORATE_KPI_JSONFIELD_EXTRA_EXCLUDED_KEYS,
    AUDIT_LOG_JSONFIELD_EXCLUDED_KEYS,
    AuditModuleChoices,
)


def get_client_ip(request: Request | None) -> str | None:
    """Extract the client IP address from a Django/DRF request."""
    if request is None:
        return None
    meta = getattr(request, "META", None)
    if meta is None:
        return None
    ip = meta.get("HTTP_X_FORWARDED_FOR") or meta.get("REMOTE_ADDR")
    if ip and "," in ip:
        ip = ip.split(",")[0].strip()
    return ip or None


def remove_keys_from_json(value: Any, excluded_keys: Iterable[str]) -> Any:
    """Recursively remove keys from dict-like JSON structures.

    This is intentionally generic so it can be reused for other JSONFields
    you might expose via audit log endpoints.
    """
    excluded = set(excluded_keys)

    if isinstance(value, dict):
        # Keep ordering stable for Python insertion-ordered dicts.
        return {
            k: remove_keys_from_json(v, excluded)
            for k, v in value.items()
            if k not in excluded
        }
    if isinstance(value, list):
        return [remove_keys_from_json(item, excluded) for item in value]
    if isinstance(value, tuple):
        return [remove_keys_from_json(item, excluded) for item in value]

    return value


def excluded_keys_for_audit_module(module: str) -> frozenset[str]:
    """Keys to strip from JSON audit payloads for a given `AuditLog.module`."""
    keys = set(AUDIT_LOG_JSONFIELD_EXCLUDED_KEYS)
    if module == AuditModuleChoices.GOVERNORATE_KPI:
        keys |= AUDIT_LOG_GOVERNORATE_KPI_JSONFIELD_EXTRA_EXCLUDED_KEYS
    return frozenset(keys)


def _collect_governorate_id_values(value: Any, out: set[str]) -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            if k == "governorate_id" and v is not None and v != "":
                out.add(str(v))
            _collect_governorate_id_values(v, out)
    elif isinstance(value, list):
        for item in value:
            _collect_governorate_id_values(item, out)


def _replace_governorate_id_with_ar_en(
    value: Any,
    id_to_names: dict[str, tuple[str, str]],
) -> Any:
    """Turn `governorate_id` into `governorate_ar` / `governorate_en` at each dict level."""
    if isinstance(value, dict):
        new: dict[str, Any] = {}
        for k, v in value.items():
            if k == "governorate_id" and v is not None and v != "":
                sid = str(v)
                name_en, name_ar = id_to_names.get(sid, ("", ""))
                new["governorate_ar"] = name_ar
                new["governorate_en"] = name_en
            else:
                new[k] = _replace_governorate_id_with_ar_en(v, id_to_names)
        return new
    if isinstance(value, list):
        return [_replace_governorate_id_with_ar_en(item, id_to_names) for item in value]
    if isinstance(value, tuple):
        return [_replace_governorate_id_with_ar_en(item, id_to_names) for item in value]
    return value


def _governorate_id_to_name_en_ar_map(ids: set[str]) -> dict[str, tuple[str, str]]:
    if not ids:
        return {}
    # Local import avoids import cycles at Django startup.
    from content.models import Governorate

    rows = Governorate.objects.filter(pk__in=ids).values_list(
        "id",
        "name_en",
        "name_ar",
    )
    return {str(pk): (name_en, name_ar or "") for pk, name_en, name_ar in rows}


def sanitize_audit_log_json_payloads(
    module: str,
    data_before: Any,
    data_after: Any,
    additional_data: Any,
) -> tuple[Any, Any, Any]:
    """Strip configured keys and apply module-specific JSON transforms for API responses."""
    excluded = excluded_keys_for_audit_module(module)
    before = remove_keys_from_json(data_before, excluded)
    after = remove_keys_from_json(data_after, excluded)
    extra = remove_keys_from_json(additional_data, excluded)

    if module == AuditModuleChoices.GOVERNORATE_KPI:
        collected: set[str] = set()
        _collect_governorate_id_values(before, collected)
        _collect_governorate_id_values(after, collected)
        _collect_governorate_id_values(extra, collected)
        id_to_names = _governorate_id_to_name_en_ar_map(collected)
        before = _replace_governorate_id_with_ar_en(before, id_to_names)
        after = _replace_governorate_id_with_ar_en(after, id_to_names)
        extra = _replace_governorate_id_with_ar_en(extra, id_to_names)

    return before, after, extra
