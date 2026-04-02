"""Integration tests for audit log read endpoints."""

from __future__ import annotations

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIRequestFactory, force_authenticate

from audit.models import AuditLog, AuditModuleChoices
from audit.views import AuditLogDetailView, AuditLogListView
from identity.models import Permission, Role, RolePermission, User, UserRole


@pytest.fixture
def user_with_audit_read_permission(db) -> User:
    """Create an employee user with audit read permission."""
    user = User.objects.create_user(
        email="audit.reader@example.com",
        password="testpass123",
        full_name="Audit Reader",
        is_active=True,
        is_verified=True,
    )
    role = Role.objects.create(
        name="Audit Reader Role",
        name_ar="دور قارئ التدقيق",
        description="Can read audit logs",
        is_active=True,
    )
    perm, _ = Permission.objects.get_or_create(
        code="audit.auditlog.read_auditlog",
        defaults={
            "description_en": "Permission to read/list audit log entries",
            "description_ar": "صلاحية قراءة/عرض سجل التدقيق",
        },
    )
    RolePermission.objects.create(role=role, permission=perm)
    UserRole.objects.create(user=user, role=role)
    return user


def _call_audit_list(user: User, query_params: dict | None = None):
    url = reverse("audit-log-list")
    if query_params:
        url += "?" + "&".join(f"{k}={v}" for k, v in query_params.items())
    request = APIRequestFactory().get(url)
    force_authenticate(request, user=user)
    request.access_context = "EMPLOYEE"
    return AuditLogListView.as_view()(request)


def _extract_list(response_data):
    """Return list payload from either paginated dict or raw list."""
    if isinstance(response_data, dict):
        return response_data.get("results", [])
    return response_data


def _call_audit_detail(user: User, audit_id: str):
    request = APIRequestFactory().get(
        reverse("audit-log-detail", kwargs={"id": audit_id}),
    )
    force_authenticate(request, user=user)
    request.access_context = "EMPLOYEE"
    return AuditLogDetailView.as_view()(request, id=audit_id)


@pytest.mark.django_db
def test_audit_list_denied_without_permission(settings):
    """Audit list should be denied when permissions enabled and user lacks permission."""
    settings.ENABLE_PERMISSIONS = True
    user = User.objects.create_user(
        email="no.audit.perm@example.com",
        password="testpass123",
        full_name="No Audit Perm",
        is_active=True,
        is_verified=True,
    )
    resp = _call_audit_list(user)
    assert resp.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_audit_list_allowed_with_permission(settings, user_with_audit_read_permission):
    """Audit list should return results for users with audit read permission."""
    settings.ENABLE_PERMISSIONS = True
    AuditLog.objects.create(action="created", module="kpi")
    AuditLog.objects.create(action="updated", module="faq")

    resp = _call_audit_list(user_with_audit_read_permission)
    assert resp.status_code == status.HTTP_200_OK
    items = _extract_list(resp.data)
    assert isinstance(items, list)
    assert len(items) >= 2


@pytest.mark.django_db
def test_audit_list_filter_by_module(settings, user_with_audit_read_permission):
    """Filtering by module should work."""
    settings.ENABLE_PERMISSIONS = True
    AuditLog.objects.create(action="created", module="kpi")
    AuditLog.objects.create(action="created", module="faq")

    resp = _call_audit_list(user_with_audit_read_permission, {"module": "kpi"})
    assert resp.status_code == status.HTTP_200_OK
    results = _extract_list(resp.data)
    assert all(item["module"] == "kpi" for item in results)


@pytest.mark.django_db
def test_audit_list_search_actor_name_and_ip(settings, user_with_audit_read_permission):
    """Searching should match actor full_name and source_ip."""
    settings.ENABLE_PERMISSIONS = True

    actor = User.objects.create_user(
        email="actor.search@example.com",
        password="testpass123",
        full_name="John Doe",
        is_active=True,
        is_verified=True,
    )

    entry = AuditLog.objects.create(
        action="created",
        module="kpi",
        actor=actor,
        source_ip="192.168.1.100",
    )

    resp = _call_audit_list(
        user_with_audit_read_permission,
        {"search": "john"},
    )
    assert resp.status_code == status.HTTP_200_OK
    results = _extract_list(resp.data)
    assert any(item["id"] == str(entry.id) for item in results)

    resp_ip = _call_audit_list(
        user_with_audit_read_permission,
        {"search": "192.168"},
    )
    assert resp_ip.status_code == status.HTTP_200_OK
    results_ip = _extract_list(resp_ip.data)
    assert any(item["id"] == str(entry.id) for item in results_ip)


@pytest.mark.django_db
def test_audit_detail_returns_diffs(settings, user_with_audit_read_permission):
    """Audit detail should expose data_before/data_after."""
    settings.ENABLE_PERMISSIONS = True
    entry = AuditLog.objects.create(
        action="updated",
        module="kpi",
        data_before={
            "name_en": "old",
            "created_by_id": "user-1",
            "nested": {"id": "nested-id", "is_archived": True, "keep": "yes"},
        },
        data_after={
            "name_en": "new",
            "id": "log-id",
            "version_number": 3,
            "nested": {"version_number": 4, "keep": "new-keep"},
        },
        additional_data={
            "foo": "bar",
            "previous_version_id": "prev-1",
            "workflow": {
                "max_cached_trend_points": 99,
                "cache_refresh_interval_hours": 12,
            },
        },
    )

    resp = _call_audit_detail(user_with_audit_read_permission, str(entry.id))
    assert resp.status_code == status.HTTP_200_OK
    assert resp.data["data_before"] == {
        "name_en": "old",
        "nested": {"keep": "yes"},
    }
    assert resp.data["data_after"] == {
        "name_en": "new",
        "nested": {"keep": "new-keep"},
    }
    assert resp.data["additional_data"] == {
        "foo": "bar",
        "workflow": {},
    }


@pytest.mark.django_db
def test_audit_detail_governorate_kpi_scrubs_descriptions_and_resolves_governorate(
    settings,
    user_with_audit_read_permission,
):
    """Governorate KPI audit JSON omits noisy fields and shows governorate name."""
    from content.models import Governorate, Region

    settings.ENABLE_PERMISSIONS = True
    region = Region.objects.create(name_en="Central", name_ar="وسط")
    gov = Governorate.objects.create(
        name_en="Amman",
        name_ar="عمان",
        code="AMM",
        region=region,
    )
    entry = AuditLog.objects.create(
        action="updated",
        module=AuditModuleChoices.GOVERNORATE_KPI,
        data_after={
            "governorate_id": str(gov.id),
            "description_en": "hidden",
            "description_ar": "مخفي",
            "name_en": "My KPI",
            "created_by_id": "user-1",
            "previous_version_id": "prev",
            "is_archived": False,
        },
    )

    resp = _call_audit_detail(user_with_audit_read_permission, str(entry.id))
    assert resp.status_code == status.HTTP_200_OK
    assert resp.data["data_after"] == {
        "governorate_ar": "عمان",
        "governorate_en": "Amman",
        "name_en": "My KPI",
    }
