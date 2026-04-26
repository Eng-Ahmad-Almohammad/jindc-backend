"""Unit tests for DashboardProviderConfig model constraints and choices."""

import pytest

from superset_integration.models import DashboardProviderConfig, EmbedTypeChoices, ProviderChoices


class TestProviderChoices:
    """Verify ProviderChoices values."""

    def test_all_expected_choices_present(self):
        values = {c[0] for c in ProviderChoices.choices}
        assert {"superset", "flourish", "metabase", "power_bi"} == values

    def test_flourish_label(self):
        assert ProviderChoices.FLOURISH.label == "Flourish"


class TestEmbedTypeChoices:
    """Verify EmbedTypeChoices values."""

    def test_all_expected_choices_present(self):
        values = {c[0] for c in EmbedTypeChoices.choices}
        assert {"script", "iframe", "token"} == values


@pytest.mark.django_db
class TestDashboardProviderConfigConstraint:
    """Integration tests for the unique constraint on DashboardProviderConfig."""

    def _make_dashboard(self):
        """Create a minimal Dashboard with minimal required fields."""
        from django.contrib.contenttypes.models import ContentType

        from content.models import ContentNode
        from superset_integration.models import Dashboard

        # Create a section ContentNode
        ct = ContentType.objects.get_for_model(ContentNode)
        dashboard = Dashboard.objects.create(
            name_en="Test",
            name_ar="اختبار",
            superset_dashboard_id_en="1",
            superset_dashboard_id_ar="1",
            content_type=ct,
            object_id="00000000000000000000000001",
        )
        return dashboard

    def test_unique_active_constraint_enforced(self):
        """Creating two active configs with same (dashboard, provider, language) must fail."""
        from django.db import IntegrityError

        dashboard = self._make_dashboard()
        DashboardProviderConfig.objects.create(
            dashboard=dashboard,
            provider="flourish",
            language="en",
            embed_type="script",
            embed_payload={"html": "<div></div>"},
            is_active=True,
        )
        with pytest.raises(IntegrityError):
            DashboardProviderConfig.objects.create(
                dashboard=dashboard,
                provider="flourish",
                language="en",
                embed_type="script",
                embed_payload={"html": "<div>2</div>"},
                is_active=True,
            )

    def test_inactive_configs_not_constrained(self):
        """Two inactive configs with same key must not violate the partial constraint."""
        dashboard = self._make_dashboard()
        DashboardProviderConfig.objects.create(
            dashboard=dashboard,
            provider="flourish",
            language="en",
            embed_type="script",
            embed_payload={"html": "<div>1</div>"},
            is_active=False,
        )
        # No exception should be raised here
        config2 = DashboardProviderConfig.objects.create(
            dashboard=dashboard,
            provider="flourish",
            language="en",
            embed_type="script",
            embed_payload={"html": "<div>2</div>"},
            is_active=False,
        )
        assert config2.pk is not None

    def test_different_languages_allowed_for_same_provider(self):
        """Active configs for the same provider but different languages must coexist."""
        dashboard = self._make_dashboard()
        DashboardProviderConfig.objects.create(
            dashboard=dashboard,
            provider="flourish",
            language="en",
            embed_type="script",
            embed_payload={"html": "<div>en</div>"},
            is_active=True,
        )
        config_ar = DashboardProviderConfig.objects.create(
            dashboard=dashboard,
            provider="flourish",
            language="ar",
            embed_type="script",
            embed_payload={"html": "<div>ar</div>"},
            is_active=True,
        )
        assert config_ar.pk is not None

    def test_str_representation(self):
        """__str__ should include dashboard id, provider and language."""
        dashboard = self._make_dashboard()
        config = DashboardProviderConfig.objects.create(
            dashboard=dashboard,
            provider="flourish",
            language="en",
            embed_type="script",
            embed_payload={"html": "<div></div>"},
        )
        assert "flourish" in str(config)
        assert "en" in str(config)
