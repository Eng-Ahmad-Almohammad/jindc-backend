"""Security tests for FlourishProviderService.

These tests verify that the allowed-host validation cannot be bypassed
and that payload size caps are enforced.
"""

import pytest
from rest_framework.exceptions import ValidationError

from superset_integration.providers.flourish import _ALLOWED_FLOURISH_HOSTS, _MAX_HTML_LENGTH, FlourishProviderService

SERVICE = FlourishProviderService()

# A minimal valid Flourish embed snippet
_VALID_SNIPPET = (
    "<div class='flourish-embed flourish-chart' data-src='visualisation/42'>"
    "</div>"
    "<script src='https://public.flourish.studio/resources/embed.js'></script>"
)


class TestFlourishAllowlistEnforcement:
    """Verify allowed Flourish host list enforcement."""

    @pytest.mark.parametrize("host", sorted(_ALLOWED_FLOURISH_HOSTS))
    def test_each_allowed_host_passes(self, host):
        """Every entry in _ALLOWED_FLOURISH_HOSTS must be accepted."""
        html = (
            f"<div class='flourish-embed'></div>"
            f"<script src='https://{host}/resources/embed.js'></script>"
        )
        SERVICE.validate_config({"embed_payload": {"html": html}})  # no exception

    @pytest.mark.parametrize(
        "evil_src",
        [
            "https://evil.com/inject.js",
            "https://flourish.evil.com/embed.js",  # subdomain bypass attempt
            "//public.flourish.studio.evil.com/embed.js",  # suffix bypass
            "data:text/javascript,alert(1)",  # data URI
        ],
    )
    def test_disallowed_hosts_rejected(self, evil_src):
        """Script tags with hosts outside the allowlist must be rejected."""
        html = (
            f"<div class='flourish-embed'></div>" f"<script src='{evil_src}'></script>"
        )
        with pytest.raises(ValidationError) as exc_info:
            SERVICE.validate_config({"embed_payload": {"html": html}})
        detail = str(exc_info.value.detail).lower()
        assert "approved" in detail or "allowed" in detail

    def test_no_script_tag_allowed(self):
        """Embed HTML without a script tag (e.g. iframe) is fine as long as no bad src."""
        html = "<div class='flourish-embed flourish-chart' data-src='visualisation/1'></div>"
        SERVICE.validate_config({"embed_payload": {"html": html}})  # no exception

    def test_mixed_valid_and_invalid_script_rejected(self):
        """If any script src is invalid, the whole snippet must be rejected."""
        html = (
            "<script src='https://public.flourish.studio/resources/embed.js'></script>"
            "<script src='https://evil.example.com/tracker.js'></script>"
        )
        with pytest.raises(ValidationError):
            SERVICE.validate_config({"embed_payload": {"html": html}})


class TestFlourishPayloadSize:
    """Verify payload size cap enforcement."""

    def test_exact_max_length_passes(self):
        """Payload at exactly _MAX_HTML_LENGTH must not be rejected."""
        html = "a" * _MAX_HTML_LENGTH
        SERVICE.validate_config({"embed_payload": {"html": html}})  # no exception

    def test_one_over_max_length_fails(self):
        """Payload one character over _MAX_HTML_LENGTH must raise ValidationError."""
        html = "a" * (_MAX_HTML_LENGTH + 1)
        with pytest.raises(ValidationError) as exc_info:
            SERVICE.validate_config({"embed_payload": {"html": html}})
        assert "exceed" in str(exc_info.value.detail).lower()

    def test_empty_html_fails(self):
        """Empty html string must raise ValidationError (not a size error)."""
        with pytest.raises(ValidationError) as exc_info:
            SERVICE.validate_config({"embed_payload": {"html": "   "}})
        assert (
            "required" in str(exc_info.value.detail).lower()
            or "empty" in str(exc_info.value.detail).lower()
        )


class TestFlourishPrepareEmbedPayload:
    """Verify prepare_embed_payload contract."""

    def test_returns_stored_payload_unchanged(self):
        """prepare_embed_payload must return the exact embed_payload dict."""
        payload = {"html": _VALID_SNIPPET, "visualisation_id": "42"}
        config = {"embed_payload": payload}
        result = SERVICE.prepare_embed_payload(config)
        assert result == payload

    def test_none_embed_payload_returns_empty_dict(self):
        """Absent embed_payload key must return empty dict, not None."""
        result = SERVICE.prepare_embed_payload({"provider": "flourish"})
        assert result == {}
