"""Regression tests: existing Superset dashboards still resolve through provider configs.

These tests verify that the data migration logic (backfill) works correctly
and that the API/serializers serve the provider config data for Superset dashboards.
"""

import pytest
from django.contrib.contenttypes.models import ContentType

from content.models import ContentNode
from superset_integration.models import Dashboard, DashboardProviderConfig
from superset_integration.serializers import DashboardDetailSerializer


def _make_superset_dashboard(
    superset_id_en="101",
    superset_id_ar="102",
    embed_uuid_en="uuid-en-101",
    embed_uuid_ar="uuid-ar-102",
    object_id="00000000000000000000000020",
):
    """Create a Dashboard that mimics a legacy Superset-backed dashboard."""
    ct = ContentType.objects.get_for_model(ContentNode)
    return Dashboard.objects.create(
        name_en="Superset Dash EN",
        name_ar="لوحة سوبرست",
        superset_dashboard_id_en=superset_id_en,
        superset_dashboard_id_ar=superset_id_ar,
        embed_uuid_en=embed_uuid_en,
        embed_uuid_ar=embed_uuid_ar,
        content_type=ct,
        object_id=object_id,
    )


def _backfill_provider_configs(dashboard):
    """Replicate the data migration logic for a single dashboard."""
    if dashboard.superset_dashboard_id_en:
        embed_payload_en = {}
        if dashboard.embed_uuid_en:
            embed_payload_en["embed_uuid"] = dashboard.embed_uuid_en
        DashboardProviderConfig.objects.create(
            dashboard=dashboard,
            provider="superset",
            language="en",
            embed_type="token",
            external_id=str(dashboard.superset_dashboard_id_en),
            embed_payload=embed_payload_en,
            is_active=True,
        )

    if dashboard.superset_dashboard_id_ar and (
        dashboard.superset_dashboard_id_ar != dashboard.superset_dashboard_id_en
    ):
        embed_payload_ar = {}
        if dashboard.embed_uuid_ar:
            embed_payload_ar["embed_uuid"] = dashboard.embed_uuid_ar
        DashboardProviderConfig.objects.create(
            dashboard=dashboard,
            provider="superset",
            language="ar",
            embed_type="token",
            external_id=str(dashboard.superset_dashboard_id_ar),
            embed_payload=embed_payload_ar,
            is_active=True,
        )


@pytest.mark.django_db
class TestSupersetBackfillRegression:
    """Verify that backfilled Superset dashboards surface correctly via the serializer."""

    def test_serializer_returns_superset_provider_configs_after_backfill(self):
        """After backfill, DashboardDetailSerializer.providers lists Superset configs."""
        dashboard = _make_superset_dashboard()
        _backfill_provider_configs(dashboard)

        data = DashboardDetailSerializer(dashboard).data
        providers = data["providers"]
        assert len(providers) == 2

        langs = {p["language"] for p in providers}
        assert langs == {"en", "ar"}

        for p in providers:
            assert p["provider"] == "superset"
            assert p["embed_type"] == "token"
            assert p["is_active"] is True

    def test_en_config_contains_embed_uuid(self):
        """English Superset config must carry the correct embed_uuid."""
        dashboard = _make_superset_dashboard(embed_uuid_en="uuid-en-check")
        _backfill_provider_configs(dashboard)

        en_config = dashboard.provider_configs.get(provider="superset", language="en")
        assert en_config.embed_payload.get("embed_uuid") == "uuid-en-check"

    def test_ar_config_contains_embed_uuid(self):
        """Arabic Superset config must carry the correct embed_uuid."""
        dashboard = _make_superset_dashboard(embed_uuid_ar="uuid-ar-check")
        _backfill_provider_configs(dashboard)

        ar_config = dashboard.provider_configs.get(provider="superset", language="ar")
        assert ar_config.embed_payload.get("embed_uuid") == "uuid-ar-check"

    def test_same_superset_id_both_languages_creates_only_en_config(self):
        """When EN/AR Superset IDs are identical, only one config row is created."""
        dashboard = _make_superset_dashboard(
            superset_id_en="200",
            superset_id_ar="200",  # same
            embed_uuid_en="uuid-200",
            embed_uuid_ar="uuid-200",  # same
            object_id="00000000000000000000000021",
        )
        _backfill_provider_configs(dashboard)

        # Same ID/UUID → only one EN row
        configs = list(dashboard.provider_configs.all())
        assert len(configs) == 1
        assert configs[0].language == "en"

    def test_backfill_external_id_matches_superset_dashboard_id(self):
        """DashboardProviderConfig.external_id must match the legacy superset_dashboard_id."""
        dashboard = _make_superset_dashboard(
            superset_id_en="777",
            superset_id_ar="888",
            object_id="00000000000000000000000022",
        )
        _backfill_provider_configs(dashboard)

        en_config = dashboard.provider_configs.get(provider="superset", language="en")
        ar_config = dashboard.provider_configs.get(provider="superset", language="ar")
        assert en_config.external_id == "777"
        assert ar_config.external_id == "888"
