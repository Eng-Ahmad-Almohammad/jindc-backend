"""Tests for CMS social media endpoints."""

import pytest

from cms.social_media.models import SocialMedia


@pytest.mark.django_db
def test_social_media_public_list_empty(api_client):
    """Test public list endpoint returns empty list when no social media exist."""
    resp = api_client.get("/api/v1/cms/social-media/")
    assert resp.status_code == 200
    assert resp.json()["data"] == []


@pytest.mark.django_db
def test_social_media_admin_create_when_permissions_disabled(api_client, settings):
    """Test admin create endpoint when permissions are disabled."""
    settings.ENABLE_PERMISSIONS = False

    payload = {
        "icon": "facebook",
        "url": "https://facebook.com/example",
    }

    resp = api_client.post(
        "/api/v1/cms/social-media/admin/",
        data=payload,
        format="json",
    )
    assert resp.status_code == 201
    assert SocialMedia.objects.filter(icon="facebook").count() == 1


@pytest.mark.django_db
def test_social_media_max_5_entries(api_client, settings):
    """Test that maximum 5 social media entries can be created."""
    settings.ENABLE_PERMISSIONS = False

    # Create 5 entries
    for i in range(5):
        SocialMedia.objects.create(
            icon=f"icon_{i}",
            url=f"https://example.com/{i}",
        )

    # Try to create a 6th entry
    payload = {
        "icon": "icon_6",
        "url": "https://example.com/6",
    }

    resp = api_client.post(
        "/api/v1/cms/social-media/admin/",
        data=payload,
        format="json",
    )
    assert resp.status_code == 400
    assert "Maximum 5 social media entries allowed" in str(resp.json()["error"])
