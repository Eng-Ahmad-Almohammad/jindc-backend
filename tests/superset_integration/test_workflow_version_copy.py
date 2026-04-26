"""Unit tests for provider config copy during dashboard version creation."""

from unittest import mock

import pytest
from django.contrib.contenttypes.models import ContentType

from content.models import ContentNode
from superset_integration.models import Dashboard, DashboardProviderConfig

VALID_FLOURISH_HTML = (
    "<div class='flourish-embed' data-src='visualisation/1'></div>"
    "<script src='https://public.flourish.studio/resources/embed.js'></script>"
)


def _make_dashboard(name="Dash", object_id="00000000000000000000000010"):
    ct = ContentType.objects.get_for_model(ContentNode)
    return Dashboard.objects.create(
        name_en=name,
        name_ar=name,
        superset_dashboard_id_en="1",
        superset_dashboard_id_ar="1",
        content_type=ct,
        object_id=object_id,
    )


@pytest.mark.django_db
class TestCopyProviderConfigs:
    """_copy_provider_configs should duplicate active configs to target dashboard."""

    def test_copies_active_configs(self):
        """Active provider configs are duplicated to the target dashboard."""
        from workflow.services import _copy_provider_configs

        source = _make_dashboard(object_id="00000000000000000000000011")
        target = _make_dashboard(object_id="00000000000000000000000012")

        DashboardProviderConfig.objects.create(
            dashboard=source,
            provider="flourish",
            language="en",
            embed_type="script",
            embed_payload={"html": VALID_FLOURISH_HTML},
            is_active=True,
        )
        DashboardProviderConfig.objects.create(
            dashboard=source,
            provider="flourish",
            language="ar",
            embed_type="script",
            embed_payload={"html": VALID_FLOURISH_HTML},
            is_active=False,  # inactive — should NOT be copied
        )

        _copy_provider_configs(source, target)

        target_configs = list(target.provider_configs.filter(is_active=True))
        assert len(target_configs) == 1
        assert target_configs[0].provider == "flourish"
        assert target_configs[0].language == "en"
        assert target_configs[0].embed_payload == {"html": VALID_FLOURISH_HTML}

    def test_copies_superset_embed_uuid(self):
        """Superset embed UUID in embed_payload is preserved during copy."""
        from workflow.services import _copy_provider_configs

        source = _make_dashboard(object_id="00000000000000000000000013")
        target = _make_dashboard(object_id="00000000000000000000000014")

        DashboardProviderConfig.objects.create(
            dashboard=source,
            provider="superset",
            language="en",
            embed_type="token",
            external_id="42",
            embed_payload={"embed_uuid": "some-uuid-en"},
            is_active=True,
        )

        _copy_provider_configs(source, target)

        copied = target.provider_configs.filter(is_active=True).first()
        assert copied is not None
        assert copied.embed_payload["embed_uuid"] == "some-uuid-en"
        assert copied.external_id == "42"

    def test_empty_source_configs_no_error(self):
        """Calling _copy_provider_configs with no source configs does not raise."""
        from workflow.services import _copy_provider_configs

        source = _make_dashboard(object_id="00000000000000000000000015")
        target = _make_dashboard(object_id="00000000000000000000000016")

        _copy_provider_configs(source, target)

        assert target.provider_configs.count() == 0
