"""Tests for per-directorate Data Auditor role creation (external-entity Excel workflow)."""

from __future__ import annotations

import pytest

from applications import views as app_views
from applications.models import Directorate
from identity.models import Role


@pytest.mark.django_db
def test_directorate_list_create_view_creates_manager_and_data_auditor_roles() -> None:
    """perform_create adds both Directorate Manager and Data Auditor roles."""
    from rest_framework.test import APIRequestFactory

    from applications.serializers import DirectorateSerializer
    from applications.views import DirectorateListCreateView

    factory = APIRequestFactory()
    request = factory.post(
        "/",
        {"name_en": "Test Dir", "name_ar": "مديرية تجريبية", "is_active": True},
        format="json",
    )

    serializer = DirectorateSerializer(
        data={
            "name_en": "Test Dir",
            "name_ar": "مديرية تجريبية",
            "is_active": True,
        },
    )
    serializer.is_valid(raise_exception=True)
    view = DirectorateListCreateView()
    view.request = request
    view.perform_create(serializer)

    directorate = Directorate.objects.get(name_en="Test Dir")
    mgr = directorate.roles.filter(name__startswith="Directorate Manager of ").first()
    aud = directorate.roles.filter(name__startswith="Data Auditor of ").first()
    assert mgr is not None
    assert aud is not None
    assert "Test Dir" in mgr.name
    assert "Test Dir" in aud.name


def test_data_auditor_role_name_helpers() -> None:
    """English/Arabic role name builders stay within length limits."""
    en = app_views._data_auditor_role_name_en("Short")
    assert en.startswith("Data Auditor of ")
    assert len(en) <= app_views._MANAGER_ROLE_NAME_MAX

    ar = app_views._data_auditor_role_name_ar("مديرية")
    assert ar.startswith("مدقق بيانات - ")
    assert len(ar) <= app_views._MANAGER_ROLE_NAME_MAX
