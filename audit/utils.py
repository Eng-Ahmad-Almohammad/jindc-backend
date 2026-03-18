"""Utility helpers for the audit app."""

from __future__ import annotations

from rest_framework.request import Request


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
