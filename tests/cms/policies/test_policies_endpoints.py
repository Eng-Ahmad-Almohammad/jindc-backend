import pytest

from cms.policies.models import PolicyPage


@pytest.mark.django_db
def test_policies_public_list_empty(api_client):
    resp = api_client.get("/api/v1/cms/policies/")
    assert resp.status_code == 200
    assert resp.json()["data"] == []


@pytest.mark.django_db
def test_policies_admin_upsert_creates_when_permissions_disabled(api_client, settings):
    settings.ENABLE_PERMISSIONS = False

    payload = {
        "slug": "usage-policy",
        "title_ar": "سياسة الاستخدام",
        "title_en": "Usage Policy",
        "description_ar": "نص عربي",
        "description_en": "English text",
    }

    resp = api_client.post(
        "/api/v1/cms/policies/admin/",
        data=payload,
        format="json",
    )
    assert resp.status_code == 201
    assert PolicyPage.objects.filter(slug="usage-policy").count() == 1
