"""Tests for CMS platforms endpoints."""

import pytest

from cms.platforms.models import Platform


@pytest.mark.django_db
def test_platforms_public_list_empty(api_client):
    """Test public list endpoint returns empty list when no platforms exist."""
    resp = api_client.get("/api/v1/cms/platforms/")
    assert resp.status_code == 200
    assert resp.json()["data"] == []


@pytest.mark.django_db
def test_platforms_admin_create_when_permissions_disabled(api_client, settings):
    """Test admin create endpoint when permissions are disabled."""
    settings.ENABLE_PERMISSIONS = False

    payload = {
        "name_ar": "منصة الاختبار",
        "name_en": "Test Platform",
        "url": "https://example.com",
    }

    resp = api_client.post(
        "/api/v1/cms/platforms/admin/",
        data=payload,
        format="json",
    )
    assert resp.status_code == 201
    assert Platform.objects.filter(name_en="Test Platform").count() == 1
