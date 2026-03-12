"""Integration tests for Directorate and Department views (public and admin).

Tests hit the actual views via API client (public) or request factory + view (admin with EMPLOYEE context).
Scenarios aligned with api-docs/applications/DIRECTORATE_DEPARTMENT_USER_SCENARIOS.md.
"""

import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APIRequestFactory, force_authenticate

from applications.models import Department, Directorate
from applications.views import (
    DepartmentDetailView,
    DepartmentListCreateView,
    DirectorateDetailView,
    DirectorateListCreateView,
)


def _public_list_data(response):
    """Extract list from public API response; API may return { data: [...], success: True } or a raw list."""
    body = response.json()
    return body.get("data", body) if isinstance(body, dict) else body


def _call_public_list_directorates(api_client):
    url = reverse("directorate-list")
    return api_client.get(url)


def _call_public_list_departments(api_client, directorate_id=None):
    url = reverse("department-list")
    if directorate_id:
        return api_client.get(url, {"directorate": str(directorate_id)})
    return api_client.get(url)


def _call_admin_directorate_create(user, data):
    request = APIRequestFactory().post(
        reverse("directorate-list-create"),
        data=data,
        format="json",
    )
    force_authenticate(request, user=user)
    request.access_context = "EMPLOYEE"
    return DirectorateListCreateView.as_view()(request)


def _call_admin_directorate_retrieve(user, pk):
    request = APIRequestFactory().get(reverse("directorate-detail", kwargs={"pk": pk}))
    force_authenticate(request, user=user)
    request.access_context = "EMPLOYEE"
    return DirectorateDetailView.as_view()(request, pk=pk)


def _call_admin_directorate_update(user, pk, data, method="patch"):
    url = reverse("directorate-detail", kwargs={"pk": pk})
    factory = APIRequestFactory()
    if method == "patch":
        request = factory.patch(url, data=data, format="json")
    else:
        request = factory.put(url, data=data, format="json")
    force_authenticate(request, user=user)
    request.access_context = "EMPLOYEE"
    return DirectorateDetailView.as_view()(request, pk=pk)


def _call_admin_department_list(user, query_params=None):
    url = reverse("department-list-create")
    if query_params:
        url += "?" + "&".join(f"{k}={v}" for k, v in query_params.items())
    request = APIRequestFactory().get(url)
    force_authenticate(request, user=user)
    request.access_context = "EMPLOYEE"
    return DepartmentListCreateView.as_view()(request)


def _call_admin_department_create(user, data):
    request = APIRequestFactory().post(
        reverse("department-list-create"),
        data=data,
        format="json",
    )
    force_authenticate(request, user=user)
    request.access_context = "EMPLOYEE"
    return DepartmentListCreateView.as_view()(request)


def _call_admin_department_retrieve(user, pk):
    request = APIRequestFactory().get(reverse("department-detail", kwargs={"pk": pk}))
    force_authenticate(request, user=user)
    request.access_context = "EMPLOYEE"
    return DepartmentDetailView.as_view()(request, pk=pk)


def _call_admin_department_update(user, pk, data, method="patch"):
    url = reverse("department-detail", kwargs={"pk": pk})
    factory = APIRequestFactory()
    if method == "patch":
        request = factory.patch(url, data=data, format="json")
    else:
        request = factory.put(url, data=data, format="json")
    force_authenticate(request, user=user)
    request.access_context = "EMPLOYEE"
    return DepartmentDetailView.as_view()(request, pk=pk)


# ---- Public: List directorates ----


@pytest.mark.django_db
def test_public_list_directorates_returns_only_active(
    api_client, directorate, directorate_inactive
):
    """Public GET directorates returns only active directorates (scenario 1.1)."""
    response = _call_public_list_directorates(api_client)
    assert response.status_code == status.HTTP_200_OK
    data = _public_list_data(response)
    assert isinstance(data, list)
    ids = [item["id"] for item in data]
    assert str(directorate.id) in ids
    assert str(directorate_inactive.id) not in ids
    for item in data:
        assert set(item.keys()) == {"id", "name_ar", "name_en"}


@pytest.mark.django_db
def test_public_list_directorates_empty_when_no_active(
    api_client, directorate_inactive
):
    """Public GET directorates returns empty list when no active directorates."""
    response = _call_public_list_directorates(api_client)
    assert response.status_code == status.HTTP_200_OK
    assert _public_list_data(response) == []


@pytest.mark.django_db
def test_public_list_directorates_no_auth_required(api_client, directorate):
    """Public GET directorates does not require authentication."""
    response = _call_public_list_directorates(api_client)
    assert response.status_code == status.HTTP_200_OK


# ---- Public: List departments ----


@pytest.mark.django_db
def test_public_list_departments_returns_only_active_under_active_directorate(
    api_client, directorate, department, department_inactive
):
    """Public GET departments returns only active departments under active directorate (scenario 1.2)."""
    response = _call_public_list_departments(api_client)
    assert response.status_code == status.HTTP_200_OK
    data = _public_list_data(response)
    ids = [item["id"] for item in data]
    assert str(department.id) in ids
    assert str(department_inactive.id) not in ids
    for item in data:
        assert (
            "id" in item
            and "name_ar" in item
            and "name_en" in item
            and "directorate" in item
        )
        assert set(item["directorate"].keys()) == {"id", "name_ar", "name_en"}


@pytest.mark.django_db
def test_public_list_departments_filter_by_directorate(
    api_client, directorate, department
):
    """Public GET departments with ?directorate=<ulid> returns only that directorate's departments."""
    response = _call_public_list_departments(api_client, directorate.id)
    assert response.status_code == status.HTTP_200_OK
    data = _public_list_data(response)
    assert all(item["directorate"]["id"] == str(directorate.id) for item in data)
    assert any(item["id"] == str(department.id) for item in data)


@pytest.mark.django_db
def test_public_list_departments_excludes_when_directorate_inactive(
    api_client, directorate, directorate_inactive
):
    """Public GET departments excludes departments under inactive directorate."""
    Department.objects.create(
        directorate=directorate_inactive,
        name_ar="قسم",
        name_en="Dept Under Inactive",
        is_active=True,
    )
    response = _call_public_list_departments(api_client)
    assert response.status_code == status.HTTP_200_OK
    # Dept under inactive directorate must not appear
    data = _public_list_data(response)
    names = [item["name_en"] for item in data]
    assert "Dept Under Inactive" not in names


# ---- Admin: Directorates ----


@pytest.mark.django_db
def test_admin_list_directorates_requires_auth(api_client, multiple_directorates):
    """Admin GET directorates returns 401 without auth."""
    request = APIRequestFactory().get(reverse("directorate-list-create"))
    response = DirectorateListCreateView.as_view()(request)
    assert response.status_code in (
        status.HTTP_401_UNAUTHORIZED,
        status.HTTP_403_FORBIDDEN,
    )


@pytest.mark.django_db
def test_admin_list_directorates_returns_all_with_permission(
    user_with_directorate_department_permissions, multiple_directorates
):
    """Admin GET directorates returns all (active and inactive) when user has read_directorate."""
    request = APIRequestFactory().get(reverse("directorate-list-create"))
    force_authenticate(request, user=user_with_directorate_department_permissions)
    request.access_context = "EMPLOYEE"
    response = DirectorateListCreateView.as_view()(request)
    assert response.status_code == status.HTTP_200_OK
    data = response.data
    if "results" in data:
        data = data["results"]
    assert len(data) == 3
    for item in data:
        assert (
            "id" in item
            and "name_ar" in item
            and "name_en" in item
            and "is_active" in item
        )


@pytest.mark.django_db
def test_admin_create_directorate_success(user_with_directorate_department_permissions):
    """Admin POST directorate creates directorate and returns 201 (scenario 2.2)."""
    data = {"name_ar": "إدارة جديدة", "name_en": "New Directorate", "is_active": True}
    response = _call_admin_directorate_create(
        user_with_directorate_department_permissions, data
    )
    assert response.status_code == status.HTTP_201_CREATED
    body = response.data
    assert body["name_en"] == "New Directorate"
    assert body["name_ar"] == "إدارة جديدة"
    assert body["is_active"] is True
    assert Directorate.objects.filter(name_en="New Directorate").exists()


@pytest.mark.django_db
def test_admin_create_directorate_duplicate_name_en_400(
    user_with_directorate_department_permissions, directorate
):
    """Admin POST directorate with duplicate name_en returns 400 (scenario 2.2)."""
    data = {
        "name_ar": "آخر",
        "name_en": directorate.name_en,
        "is_active": True,
    }
    response = _call_admin_directorate_create(
        user_with_directorate_department_permissions, data
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_admin_retrieve_directorate_success(
    user_with_directorate_department_permissions, directorate
):
    """Admin GET directorate detail returns 200 (scenario 2.3)."""
    response = _call_admin_directorate_retrieve(
        user_with_directorate_department_permissions, str(directorate.id)
    )
    assert response.status_code == status.HTTP_200_OK
    body = response.data
    assert body["id"] == str(directorate.id)
    assert body["name_en"] == directorate.name_en


@pytest.mark.django_db
def test_admin_retrieve_directorate_invalid_pk_404(
    user_with_directorate_department_permissions,
):
    """Admin GET directorate with invalid pk returns 404."""
    response = _call_admin_directorate_retrieve(
        user_with_directorate_department_permissions, "01HZXXXXXXXXXXXXXXXXXXXX"
    )
    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_admin_update_directorate_deactivate_cascades_to_departments(
    user_with_directorate_department_permissions, directorate
):
    """Admin PATCH directorate is_active=false deactivates all child departments (scenario 2.4)."""
    dept = Department.objects.create(
        directorate=directorate,
        name_ar="قسم",
        name_en="Dept",
        is_active=True,
    )
    response = _call_admin_directorate_update(
        user_with_directorate_department_permissions,
        str(directorate.id),
        {"is_active": False},
    )
    assert response.status_code == status.HTTP_200_OK
    directorate.refresh_from_db()
    dept.refresh_from_db()
    assert directorate.is_active is False
    assert dept.is_active is False


@pytest.mark.django_db
def test_admin_update_directorate_reactivate_cascades_to_departments(
    user_with_directorate_department_permissions, directorate
):
    """Admin PATCH directorate is_active=true reactivates all child departments (scenario 2.4)."""
    dept = Department.objects.create(
        directorate=directorate,
        name_ar="قسم",
        name_en="Dept",
        is_active=False,
    )
    directorate.is_active = False
    directorate.save()
    response = _call_admin_directorate_update(
        user_with_directorate_department_permissions,
        str(directorate.id),
        {"is_active": True},
    )
    assert response.status_code == status.HTTP_200_OK
    directorate.refresh_from_db()
    dept.refresh_from_db()
    assert directorate.is_active is True
    assert dept.is_active is True


# ---- Admin: Departments ----


@pytest.mark.django_db
def test_admin_list_departments_with_permission(
    user_with_directorate_department_permissions, multiple_departments, directorate
):
    """Admin GET departments returns all departments when user has read_department."""
    response = _call_admin_department_list(user_with_directorate_department_permissions)
    assert response.status_code == status.HTTP_200_OK
    data = response.data
    if "results" in data:
        data = data["results"]
    assert len(data) >= 3
    for item in data:
        assert "directorate" in item and "name_en" in item and "is_active" in item


@pytest.mark.django_db
def test_admin_create_department_success(
    user_with_directorate_department_permissions, directorate
):
    """Admin POST department with active directorate returns 201 (scenario 3.2)."""
    data = {
        "directorate": str(directorate.id),
        "name_ar": "قسم جديد",
        "name_en": "New Department",
        "is_active": True,
    }
    response = _call_admin_department_create(
        user_with_directorate_department_permissions, data
    )
    assert response.status_code == status.HTTP_201_CREATED
    body = response.data
    assert body["name_en"] == "New Department"
    assert body["directorate"] == str(directorate.id)
    assert Department.objects.filter(
        name_en="New Department", directorate=directorate
    ).exists()


@pytest.mark.django_db
def test_admin_create_department_inactive_directorate_400(
    user_with_directorate_department_permissions, directorate_inactive
):
    """Admin POST department with inactive directorate returns 400 (scenario 3.2)."""
    data = {
        "directorate": str(directorate_inactive.id),
        "name_ar": "قسم",
        "name_en": "Dept",
        "is_active": True,
    }
    response = _call_admin_department_create(
        user_with_directorate_department_permissions, data
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    errors = (
        response.data.get("errors", response.data)
        if isinstance(response.data, dict)
        else response.data
    )
    if isinstance(errors, list):
        assert any(e.get("attr") == "directorate" for e in errors)
    else:
        assert "directorate" in errors


@pytest.mark.django_db
def test_admin_retrieve_department_success(
    user_with_directorate_department_permissions, department
):
    """Admin GET department detail returns 200 (scenario 3.3)."""
    response = _call_admin_department_retrieve(
        user_with_directorate_department_permissions, str(department.id)
    )
    assert response.status_code == status.HTTP_200_OK
    body = response.data
    assert body["id"] == str(department.id)
    assert body["name_en"] == department.name_en


@pytest.mark.django_db
def test_admin_update_department_activate_when_directorate_inactive_400(
    user_with_directorate_department_permissions, department
):
    """Admin PATCH department is_active=true when directorate is inactive returns 400 (scenario 3.4)."""
    department.directorate.is_active = False
    department.directorate.save()
    department.is_active = False
    department.save()
    response = _call_admin_department_update(
        user_with_directorate_department_permissions,
        str(department.id),
        {"is_active": True},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    errors = (
        response.data.get("errors", response.data)
        if isinstance(response.data, dict)
        else response.data
    )
    if isinstance(errors, list):
        assert any(e.get("attr") == "is_active" for e in errors)
    else:
        assert "is_active" in errors


@pytest.mark.django_db
def test_admin_update_department_directorate_to_inactive_400(
    user_with_directorate_department_permissions, department, directorate_inactive
):
    """Admin PATCH department to assign inactive directorate returns 400 (scenario 3.4)."""
    response = _call_admin_department_update(
        user_with_directorate_department_permissions,
        str(department.id),
        {"directorate": str(directorate_inactive.id)},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    errors = (
        response.data.get("errors", response.data)
        if isinstance(response.data, dict)
        else response.data
    )
    if isinstance(errors, list):
        assert any(e.get("attr") == "directorate" for e in errors)
    else:
        assert "directorate" in response.data
