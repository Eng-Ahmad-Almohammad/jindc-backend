"""SMS transport via the configured private SMS gateway."""

from __future__ import annotations

import logging
import urllib.parse

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def send_sms(phone_number: str, message: str) -> bool:
    """Send an SMS using the configured private SMS HTTP API.

    The SMS gateway is expected to accept an HTTP GET with query parameters:
    - ``UserName``
    - ``Password``
    - ``messagebody``
    - ``destination``

    Returns:
        True when the gateway call succeeds (and doesn't return an ``error`` field).
    """
    if not phone_number or not message:
        return False

    base_url = (getattr(settings, "SMS_API_BASE_URL", None) or "").strip()
    username = (getattr(settings, "SMS_API_USERNAME", None) or "").strip()
    password = (getattr(settings, "SMS_API_PASSWORD", None) or "").strip()

    if not (base_url and username and password):
        logger.warning(
            "SMS skipped: configure SMS_API_BASE_URL, SMS_API_USERNAME, and SMS_API_PASSWORD",
        )
        return False

    dest = phone_number.strip()
    if not dest:
        return False

    # Gateway expects local format with a leading 0.
    if dest[0] != "0":
        dest = f"0{dest}"

    params = {
        "UserName": username,
        "Password": password,
        "messagebody": message,
        "destination": dest,
    }

    url = f"{base_url}?{urllib.parse.urlencode(params)}"
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
    except requests.RequestException as exc:
        logger.error("SMS request failed for %s: %s", dest, exc)
        return False

    # If the gateway returns JSON and includes an error field, treat as failure.
    try:
        data = response.json()
        if isinstance(data, dict) and data.get("error"):
            logger.error("SMS API returned error: %s", data)
            return False
    except ValueError:
        # Non-JSON response is treated as success (some gateways return empty body).
        pass

    return True
