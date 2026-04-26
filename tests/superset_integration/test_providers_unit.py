"""Unit tests for dashboard provider services (Flourish, Superset, factory)."""

from unittest import mock

import pytest
from rest_framework.exceptions import ValidationError

from superset_integration.providers.factory import ProviderServiceFactory
from superset_integration.providers.flourish import FlourishProviderService
from superset_integration.providers.superset import SupersetProviderService

# ---------------------------------------------------------------------------
# Flourish Provider
# ---------------------------------------------------------------------------


class TestFlourishProviderService:
    """Tests for FlourishProviderService.validate_config and prepare_embed_payload."""

    SERVICE = FlourishProviderService()

    VALID_HTML = (
        "<div class='flourish-embed flourish-chart' data-src='visualisation/123'>"
        "</div>"
        "<script src='https://public.flourish.studio/resources/embed.js'></script>"
    )

    def test_valid_config_passes(self):
        """Provide valid Flourish HTML — should return config unchanged."""
        config = {"embed_payload": {"html": self.VALID_HTML}}
        result = self.SERVICE.validate_config(config)
        assert result == config

    def test_missing_html_raises(self):
        """Empty embed_payload.html must raise ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            self.SERVICE.validate_config({"embed_payload": {"html": ""}})
        assert "embed_payload" in str(exc_info.value.detail)

    def test_no_embed_payload_raises(self):
        """Absent embed_payload must raise ValidationError."""
        with pytest.raises(ValidationError):
            self.SERVICE.validate_config({})

    def test_html_too_long_raises(self):
        """HTML exceeding MAX_HTML_LENGTH must raise ValidationError."""
        long_html = "x" * 10_001
        with pytest.raises(ValidationError) as exc_info:
            self.SERVICE.validate_config({"embed_payload": {"html": long_html}})
        assert "exceed" in str(exc_info.value.detail).lower()

    def test_disallowed_script_src_raises(self):
        """Script loading from an unknown domain must raise ValidationError."""
        html = (
            "<div class='flourish-embed'></div>"
            "<script src='https://evil.example.com/inject.js'></script>"
        )
        with pytest.raises(ValidationError) as exc_info:
            self.SERVICE.validate_config({"embed_payload": {"html": html}})
        assert "approved" in str(exc_info.value.detail).lower()

    def test_allowed_cdn_host_passes(self):
        """Script from cdn.flourish.studio must be accepted."""
        html = (
            "<div class='flourish-embed' data-src='visualisation/1'></div>"
            "<script src='https://cdn.flourish.studio/resources/embed.js'></script>"
        )
        config = {"embed_payload": {"html": html}}
        result = self.SERVICE.validate_config(config)
        assert result == config

    def test_prepare_embed_payload_returns_payload(self):
        """prepare_embed_payload must return the stored embed_payload dict."""
        config = {"embed_payload": {"html": self.VALID_HTML, "extra": True}}
        assert self.SERVICE.prepare_embed_payload(config) == {
            "html": self.VALID_HTML,
            "extra": True,
        }

    def test_prepare_embed_payload_empty(self):
        """Missing embed_payload key returns empty dict."""
        assert self.SERVICE.prepare_embed_payload({}) == {}


# ---------------------------------------------------------------------------
# Superset Provider
# ---------------------------------------------------------------------------


class TestSupersetProviderService:
    """Tests for SupersetProviderService.validate_config and prepare_embed_payload."""

    SERVICE = SupersetProviderService()

    def test_valid_external_id_passes(self):
        """Integer-compatible external_id should pass validation."""
        config = {"external_id": "42"}
        result = self.SERVICE.validate_config(config)
        assert result == config

    def test_missing_external_id_raises(self):
        """Absent external_id must raise ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            self.SERVICE.validate_config({})
        assert "external_id" in str(exc_info.value.detail)

    def test_non_integer_external_id_raises(self):
        """Non-numeric external_id must raise ValidationError."""
        with pytest.raises(ValidationError):
            self.SERVICE.validate_config({"external_id": "not-a-number"})

    def test_prepare_embed_payload_calls_superset(self):
        """prepare_embed_payload should call SupersetClientManager and return embed_uuid."""
        with (
            mock.patch(
                "superset_integration.superset_client.SupersetClientManager.get_dashboard_by_id",
            ) as mock_get,
            mock.patch(
                "superset_integration.superset_client.SupersetClientManager.enable_dashboard_embedding",
                return_value="test-uuid-abc",
            ) as mock_enable,
        ):
            mock_get.return_value = {"id": 42, "dashboard_title": "Test"}
            result = self.SERVICE.prepare_embed_payload({"external_id": "42"})

        assert result == {"embed_uuid": "test-uuid-abc"}
        mock_get.assert_called_once_with(42)
        mock_enable.assert_called_once_with(42)

    def test_prepare_embed_payload_dashboard_not_found_raises(self):
        """When Superset returns not found, ValidationError should be raised."""
        with mock.patch(
            "superset_integration.superset_client.SupersetClientManager.get_dashboard_by_id",
            side_effect=Exception("404 not found"),
        ):
            with pytest.raises(ValidationError) as exc_info:
                self.SERVICE.prepare_embed_payload({"external_id": "999"})
        assert "not found" in str(exc_info.value.detail).lower()


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


class TestProviderServiceFactory:
    """Tests for ProviderServiceFactory.get_service."""

    def test_returns_flourish_service(self):
        """Factory must return FlourishProviderService for 'flourish'."""
        service = ProviderServiceFactory.get_service("flourish")
        assert isinstance(service, FlourishProviderService)

    def test_returns_superset_service(self):
        """Factory must return SupersetProviderService for 'superset'."""
        service = ProviderServiceFactory.get_service("superset")
        assert isinstance(service, SupersetProviderService)

    def test_unknown_provider_raises(self):
        """Unsupported provider key must raise ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            ProviderServiceFactory.get_service("unknown_bi_tool")
        assert "provider" in str(exc_info.value.detail)
