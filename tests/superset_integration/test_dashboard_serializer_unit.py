"""Unit tests for DashboardCreateUpdateSerializer with provider configs."""

from unittest import mock

import pytest
from django.contrib.contenttypes.models import ContentType

from content.models import ContentNode
from superset_integration.models import Dashboard, DashboardProviderConfig
from superset_integration.serializers import DashboardCreateUpdateSerializer, DashboardDetailSerializer

VALID_FLOURISH_HTML = (
    "<div class='flourish-embed flourish-chart' data-src='visualisation/123'>"
    "</div>"
    "<script src='https://public.flourish.studio/resources/embed.js'></script>"
)


def _make_section(name="Test Section"):
    """Create a published section ContentNode."""
    from unittest.mock import patch

    node = ContentNode(
        type="section",
        name_en=name,
        name_ar=name,
    )
    # Bypass is_published to avoid needing a full workflow setup
    with patch.object(
        ContentNode, "is_published", new_callable=lambda: property(lambda self: True)
    ):
        node.save()
    return node


def _make_mock_request(user=None):
    """Return a minimal mock request object."""

    class MockUser:
        is_authenticated = False

    class MockRequest:
        user = MockUser()

    req = MockRequest()
    if user:
        req.user = user
    return req


# ---------------------------------------------------------------------------
# Serializer validation tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestDashboardCreateUpdateSerializerValidation:
    """Validation-level tests — no DB writes, mock entity_id resolution."""

    VALID_SECTION_ID = "00000000000000000000000001"

    def _make_valid_published_section(self):
        from unittest.mock import patch

        with patch.object(
            ContentNode,
            "is_published",
            new_callable=lambda: property(lambda self: True),
        ):
            node = ContentNode.objects.create(
                id=self.VALID_SECTION_ID,
                type="section",
                name_en="Sec",
                name_ar="قسم",
            )
        return node

    def test_flourish_provider_create_valid(self):
        """Valid Flourish provider payload must deserialize without errors."""
        section = self._make_valid_published_section()

        with mock.patch.object(
            ContentNode,
            "is_published",
            new_callable=lambda: property(lambda self: True),
        ):
            serializer = DashboardCreateUpdateSerializer(
                data={
                    "name_en": "My Dashboard",
                    "name_ar": "لوحتي",
                    "entity_id": str(section.id),
                    "providers": [
                        {
                            "provider": "flourish",
                            "language": "en",
                            "embed_type": "script",
                            "embed_payload": {"html": VALID_FLOURISH_HTML},
                        }
                    ],
                },
                context={"request": _make_mock_request()},
            )
            assert serializer.is_valid(), serializer.errors

    def test_missing_entity_id_fails(self):
        """Absent entity_id on create must return validation error."""
        serializer = DashboardCreateUpdateSerializer(
            data={"name_en": "Dash", "name_ar": "لوحة"},
            context={"request": _make_mock_request()},
        )
        assert not serializer.is_valid()
        assert "entity_id" in serializer.errors

    def test_invalid_provider_choice_fails(self):
        """An unrecognised provider value must fail ChoiceField validation."""
        section = self._make_valid_published_section()

        with mock.patch.object(
            ContentNode,
            "is_published",
            new_callable=lambda: property(lambda self: True),
        ):
            serializer = DashboardCreateUpdateSerializer(
                data={
                    "name_en": "D",
                    "name_ar": "ل",
                    "entity_id": str(section.id),
                    "providers": [
                        {
                            "provider": "invalid_bi",
                            "language": "en",
                            "embed_type": "script",
                            "embed_payload": {"html": VALID_FLOURISH_HTML},
                        }
                    ],
                },
                context={"request": _make_mock_request()},
            )
            assert not serializer.is_valid()
            # providers[0].provider should fail
            assert "providers" in serializer.errors


@pytest.mark.django_db
class TestDashboardDetailSerializerProviders:
    """Test that DashboardDetailSerializer includes active provider configs."""

    def _make_dashboard_with_configs(self):
        ct = ContentType.objects.get_for_model(ContentNode)
        dashboard = Dashboard.objects.create(
            name_en="Dash",
            name_ar="لوحة",
            superset_dashboard_id_en="1",
            superset_dashboard_id_ar="1",
            content_type=ct,
            object_id="00000000000000000000000002",
        )
        DashboardProviderConfig.objects.create(
            dashboard=dashboard,
            provider="flourish",
            language="en",
            embed_type="script",
            embed_payload={"html": VALID_FLOURISH_HTML},
            is_active=True,
        )
        DashboardProviderConfig.objects.create(
            dashboard=dashboard,
            provider="flourish",
            language="ar",
            embed_type="script",
            embed_payload={"html": VALID_FLOURISH_HTML},
            is_active=False,  # inactive — should not appear
        )
        return dashboard

    def test_providers_field_lists_active_configs(self):
        """DashboardDetailSerializer.providers must only return active configs."""
        dashboard = self._make_dashboard_with_configs()
        data = DashboardDetailSerializer(dashboard).data
        assert "providers" in data
        assert len(data["providers"]) == 1
        assert data["providers"][0]["provider"] == "flourish"
        assert data["providers"][0]["language"] == "en"

    def test_providers_field_contains_embed_payload(self):
        """Provider config data must include the embed_payload."""
        dashboard = self._make_dashboard_with_configs()
        data = DashboardDetailSerializer(dashboard).data
        config = data["providers"][0]
        assert "embed_payload" in config
        assert "html" in config["embed_payload"]

    def test_no_superset_id_fields_in_response(self):
        """Legacy superset_dashboard_id_en/ar must not appear in detail response."""
        dashboard = self._make_dashboard_with_configs()
        data = DashboardDetailSerializer(dashboard).data
        assert "superset_dashboard_id_en" not in data
        assert "superset_dashboard_id_ar" not in data
        assert "embed_uuid_en" not in data
        assert "embed_uuid_ar" not in data
