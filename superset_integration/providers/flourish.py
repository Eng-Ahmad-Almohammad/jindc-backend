"""Flourish provider service.

Flourish recommends script-based embedding:
  https://help.flourish.studio/article/99-embed-a-visualisation

The user submits raw HTML (the div + script block that Flourish supplies) as
``embed_payload.html``.  This service validates that the HTML only loads scripts
from approved Flourish domains and caps payload size to prevent abuse.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import ValidationError

from .base import BaseProviderService

# Official Flourish CDN domains for script src attributes.
# Only exact hostname matches are accepted — suffix/subdomain tricks are rejected.
_ALLOWED_FLOURISH_HOSTS: frozenset[str] = frozenset(
    {
        "flo.uri.sh",
        "public.flourish.studio",
        "cdn.flourish.studio",
    },
)

_MAX_HTML_LENGTH = 10_000
_SCRIPT_SRC_RE = re.compile(r"<script[^>]+src=[\"']([^\"']+)[\"']", re.IGNORECASE)


def _src_host_is_allowed(src: str) -> bool:
    """Return True if the script ``src`` URL resolves to an approved Flourish host.

    Uses ``urllib.parse.urlparse`` so that subdomain-stuffing attacks like
    ``//public.flourish.studio.evil.com/embed.js`` are correctly rejected.
    """
    try:
        parsed = urlparse(src if "://" in src else f"https:{src}")
        hostname = parsed.hostname or ""
    except ValueError:
        return False
    return hostname in _ALLOWED_FLOURISH_HOSTS


class FlourishProviderService(BaseProviderService):
    """Handles Flourish script-embed storage and validation.

    No external API calls are needed.  The user provides the embed snippet
    (``embed_payload.html``) verbatim; we validate it and store it as-is.
    The frontend renders it inside a sandboxed iframe or injects it directly.
    """

    def validate_config(
        self: "FlourishProviderService",
        config_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate Flourish embed HTML payload.

        Rules:
        - ``embed_payload.html`` must be present and non-empty.
        - HTML must not exceed ``_MAX_HTML_LENGTH`` characters.
        - Any ``<script src="...">`` tags must load from approved Flourish domains.
        """
        embed_payload = config_data.get("embed_payload") or {}
        html = (embed_payload.get("html") or "").strip()

        if not html:
            raise ValidationError(
                {
                    "embed_payload": [
                        _(
                            "Flourish embed HTML is required "
                            "(embed_payload.html must not be empty).",
                        ),
                    ],
                },
            )

        if len(html) > _MAX_HTML_LENGTH:
            raise ValidationError(
                {
                    "embed_payload": [
                        _(
                            "Embed HTML exceeds the maximum allowed length of "
                            "%(max)d characters.",
                        )
                        % {"max": _MAX_HTML_LENGTH},
                    ],
                },
            )

        for match in _SCRIPT_SRC_RE.finditer(html):
            src = match.group(1)
            if not _src_host_is_allowed(src):
                raise ValidationError(
                    {
                        "embed_payload": [
                            _(
                                "Script src '%(src)s' is not from an approved "
                                "Flourish domain.  Allowed domains: %(domains)s.",
                            )
                            % {
                                "src": src,
                                "domains": ", ".join(sorted(_ALLOWED_FLOURISH_HOSTS)),
                            },
                        ],
                    },
                )

        return config_data

    def prepare_embed_payload(
        self: "FlourishProviderService",
        config_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Return the embed_payload as-is; no external API call required."""
        return config_data.get("embed_payload") or {}
