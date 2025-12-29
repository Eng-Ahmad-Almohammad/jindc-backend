"""Integration tests for KPI API endpoints."""

from decimal import Decimal
from unittest.mock import patch

import pytest
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from rest_framework import status

from content.models import ContentNode, Governorate, MainPage
from kpi.models import KPI, KPIPlacement

# ============================================================
# Public API Tests
# ============================================================


@pytest.mark.django_db
def test_public_kpi_list_empty(api_client):
    """Test listing KPIs when database is empty."""
    url = reverse("kpi-list")
    response = api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    assert data == []


@pytest.mark.django_db
def test_public_kpi_list_with_data(api_client, multiple_kpis):
    """Test listing KPIs returns all KPIs."""
    url = reverse("kpi-list")
    response = api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    assert len(data) == 3


@pytest.mark.django_db
def test_public_kpi_list_response_structure(api_client, kpi):
    """Test KPI list response has correct structure."""
    url = reverse("kpi-list")
    response = api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    kpi_data = data[0]

    expected_fields = {
        "id",
        "name_en",
        "name_ar",
        "description_en",
        "description_ar",
        "superset_chart_id",
        "refresh_period",
        "positive_change_color",
        "negative_change_color",
        "current_value",
        "previous_value",
        "icon",
        "unit_en",
        "unit_ar",
        "placements_count",
        "placements",
        "created_at",
        "updated_at",
    }
    assert set(kpi_data.keys()) == expected_fields


@pytest.mark.django_db
def test_public_kpi_list_filter_by_main(
    api_client, kpi_with_main_placement, multiple_kpis
):
    """Test filtering KPIs by main place."""
    url = reverse("kpi-list")
    response = api_client.get(url, {"place": "main"})

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    assert len(data) == 1
    assert data[0]["id"] == str(kpi_with_main_placement.id)


@pytest.mark.django_db
def test_public_kpi_list_filter_by_governorate(
    api_client, kpi_with_governorate_placement, governorate
):
    """Test filtering KPIs by governorate place."""
    url = reverse("kpi-list")
    response = api_client.get(url, {"place": "gov", "id": str(governorate.id)})

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    assert len(data) == 1
    assert data[0]["id"] == str(kpi_with_governorate_placement.id)


@pytest.mark.django_db
def test_public_kpi_list_filter_by_topic(api_client, kpi_with_topic_placement, topic):
    """Test filtering KPIs by topic place."""
    url = reverse("kpi-list")
    response = api_client.get(url, {"place": "topic", "id": str(topic.id)})

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    assert len(data) == 1
    assert data[0]["id"] == str(kpi_with_topic_placement.id)


@pytest.mark.django_db
def test_public_kpi_list_filter_by_section(
    api_client, kpi_with_section_placement, section
):
    """Test filtering KPIs by section place."""
    url = reverse("kpi-list")
    response = api_client.get(url, {"place": "section", "id": str(section.id)})

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    assert len(data) == 1
    assert data[0]["id"] == str(kpi_with_section_placement.id)


@pytest.mark.django_db
def test_public_kpi_list_no_authentication_required(api_client, kpi):
    """Test that public KPI list doesn't require authentication."""
    url = reverse("kpi-list")
    response = api_client.get(url)

    assert response.status_code == status.HTTP_200_OK


# ============================================================
# Admin API Tests - List & Create
# ============================================================


@pytest.mark.django_db
def test_admin_kpi_list_requires_authentication(api_client):
    """Test that admin KPI list requires authentication."""
    url = reverse("kpi-admin-list-create")
    response = api_client.get(url)

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_kpi_list_requires_permission(authenticated_api_client):
    """Test that admin KPI list requires list_kpis permission."""
    # Note: authenticated_api_client has permissions, so this should work
    url = reverse("kpi-admin-list-create")
    response = authenticated_api_client.get(url)

    assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_admin_kpi_list_with_data(authenticated_api_client, multiple_kpis):
    """Test admin listing KPIs returns all KPIs."""
    url = reverse("kpi-admin-list-create")
    response = authenticated_api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    assert len(data) == 3


@pytest.mark.django_db
def test_admin_kpi_create_requires_permission(api_client, kpi_data, main_page):
    """Test that admin KPI create requires create_kpi permission."""
    kpi_data["placements"] = [{"place": "main"}]
    url = reverse("kpi-admin-list-create")
    response = api_client.post(url, kpi_data, format="json")

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_kpi_create_with_valid_data(
    authenticated_api_client, kpi_data, main_page, mock_extract_kpi_value
):
    """Test creating a KPI with valid data."""
    kpi_data["placements"] = [{"place": "main"}]
    url = reverse("kpi-admin-list-create")
    response = authenticated_api_client.post(url, kpi_data, format="json")

    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()["data"]
    assert data["name_en"] == kpi_data["name_en"]
    assert data["superset_chart_id"] == kpi_data["superset_chart_id"]

    # Verify KPI was created in database
    assert KPI.objects.filter(superset_chart_id=kpi_data["superset_chart_id"]).exists()
    kpi = KPI.objects.get(superset_chart_id=kpi_data["superset_chart_id"])
    assert kpi.placements.count() == 1


@pytest.mark.django_db
def test_admin_kpi_create_fetches_initial_value(
    authenticated_api_client, kpi_data, main_page, mock_extract_kpi_value
):
    """Test that KPI creation fetches initial value from Superset."""
    kpi_data["placements"] = [{"place": "main"}]
    url = reverse("kpi-admin-list-create")
    response = authenticated_api_client.post(url, kpi_data, format="json")

    assert response.status_code == status.HTTP_201_CREATED
    kpi = KPI.objects.get(superset_chart_id=kpi_data["superset_chart_id"])
    assert kpi.current_value == Decimal("1000.00")


@pytest.mark.django_db
def test_admin_kpi_create_with_multiple_placements(
    authenticated_api_client, kpi_data, main_page, governorate, mock_extract_kpi_value
):
    """Test creating a KPI with multiple placements."""
    kpi_data["placements"] = [
        {"place": "main"},
        {"place": "gov", "id": str(governorate.id)},
    ]
    url = reverse("kpi-admin-list-create")
    response = authenticated_api_client.post(url, kpi_data, format="json")

    assert response.status_code == status.HTTP_201_CREATED
    kpi = KPI.objects.get(superset_chart_id=kpi_data["superset_chart_id"])
    assert kpi.placements.count() == 2


@pytest.mark.django_db
def test_admin_kpi_create_invalid_data(authenticated_api_client):
    """Test creating a KPI with invalid data."""
    url = reverse("kpi-admin-list-create")
    response = authenticated_api_client.post(url, {}, format="json")

    assert response.status_code == status.HTTP_400_BAD_REQUEST


# ============================================================
# Admin API Tests - Retrieve, Update, Delete
# ============================================================


@pytest.mark.django_db
def test_admin_kpi_retrieve_requires_permission(api_client, kpi):
    """Test that admin KPI retrieve requires view_kpi permission."""
    url = reverse("kpi-admin-retrieve-update-destroy", kwargs={"id": str(kpi.id)})
    response = api_client.get(url)

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_kpi_retrieve_with_valid_id(authenticated_api_client, kpi):
    """Test retrieving a KPI by ID."""
    url = reverse("kpi-admin-retrieve-update-destroy", kwargs={"id": str(kpi.id)})
    response = authenticated_api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    assert data["id"] == str(kpi.id)
    assert data["name_en"] == kpi.name_en


@pytest.mark.django_db
def test_admin_kpi_retrieve_not_found(authenticated_api_client):
    """Test retrieving a non-existent KPI returns 404."""
    url = reverse("kpi-admin-retrieve-update-destroy", kwargs={"id": "invalid-id"})
    response = authenticated_api_client.get(url)

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_admin_kpi_update_requires_permission(api_client, kpi, kpi_data):
    """Test that admin KPI update requires update_kpi permission."""
    url = reverse("kpi-admin-retrieve-update-destroy", kwargs={"id": str(kpi.id)})
    response = api_client.put(url, kpi_data, format="json")

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_kpi_update_with_valid_data(
    authenticated_api_client, kpi, kpi_data, main_page
):
    """Test updating a KPI with valid data."""
    kpi_data["name_en"] = "Updated KPI Name"
    kpi_data["placements"] = [{"place": "main"}]
    url = reverse("kpi-admin-retrieve-update-destroy", kwargs={"id": str(kpi.id)})
    response = authenticated_api_client.put(url, kpi_data, format="json")

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    assert data["name_en"] == "Updated KPI Name"

    # Verify KPI was updated in database
    kpi.refresh_from_db()
    assert kpi.name_en == "Updated KPI Name"


@pytest.mark.django_db
def test_admin_kpi_delete_requires_permission(api_client, kpi):
    """Test that admin KPI delete requires delete_kpi permission."""
    url = reverse("kpi-admin-retrieve-update-destroy", kwargs={"id": str(kpi.id)})
    response = api_client.delete(url)

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_kpi_delete_with_valid_id(authenticated_api_client, kpi):
    """Test deleting a KPI by ID."""
    kpi_id = str(kpi.id)
    url = reverse("kpi-admin-retrieve-update-destroy", kwargs={"id": kpi_id})
    response = authenticated_api_client.delete(url)

    assert response.status_code == status.HTTP_204_NO_CONTENT

    # Verify KPI was deleted from database
    assert not KPI.objects.filter(id=kpi_id).exists()


# ============================================================
# Admin API Tests - Preview
# ============================================================


@pytest.mark.django_db
def test_admin_kpi_preview_requires_permission(api_client, kpi):
    """Test that admin KPI preview requires view_kpi permission."""
    url = reverse("kpi-admin-preview", kwargs={"id": str(kpi.id)})
    response = api_client.get(url)

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_kpi_preview_with_valid_id(
    authenticated_api_client, kpi, mock_extract_kpi_value
):
    """Test previewing a KPI value from Superset."""
    url = reverse("kpi-admin-preview", kwargs={"id": str(kpi.id)})
    response = authenticated_api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    assert "preview_value" in data
    assert "cached_current_value" in data
    assert data["preview_value"] == "1000.00"


@pytest.mark.django_db
def test_admin_kpi_preview_not_found(authenticated_api_client):
    """Test previewing a non-existent KPI returns 404."""
    url = reverse("kpi-admin-preview", kwargs={"id": "invalid-id"})
    response = authenticated_api_client.get(url)

    assert response.status_code == status.HTTP_404_NOT_FOUND


# ============================================================
# Admin API Tests - Refresh
# ============================================================


@pytest.mark.django_db
def test_admin_kpi_refresh_requires_permission(api_client, kpi):
    """Test that admin KPI refresh requires update_kpi permission."""
    url = reverse("kpi-admin-refresh", kwargs={"id": str(kpi.id)})
    response = api_client.put(url, {"save_current_as_previous": True}, format="json")

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_kpi_refresh_with_save_current_as_previous(
    authenticated_api_client, kpi, mock_extract_kpi_value
):
    """Test refreshing a KPI with save_current_as_previous=True."""
    original_current = kpi.current_value
    original_previous = kpi.previous_value

    url = reverse("kpi-admin-refresh", kwargs={"id": str(kpi.id)})
    response = authenticated_api_client.put(
        url,
        {"save_current_as_previous": True},
        format="json",
    )

    assert response.status_code == status.HTTP_200_OK

    # Verify values were updated
    kpi.refresh_from_db()
    assert kpi.current_value == Decimal("1000.00")
    assert kpi.previous_value == original_current
    assert kpi.last_snapshot_date is not None


@pytest.mark.django_db
def test_admin_kpi_refresh_without_save_current_as_previous(
    authenticated_api_client, kpi, mock_extract_kpi_value
):
    """Test refreshing a KPI with save_current_as_previous=False."""
    original_previous = kpi.previous_value

    url = reverse("kpi-admin-refresh", kwargs={"id": str(kpi.id)})
    response = authenticated_api_client.put(
        url,
        {"save_current_as_previous": False},
        format="json",
    )

    assert response.status_code == status.HTTP_200_OK

    # Verify only current_value was updated
    kpi.refresh_from_db()
    assert kpi.current_value == Decimal("1000.00")
    assert kpi.previous_value == original_previous  # Should remain unchanged


@pytest.mark.django_db
def test_admin_kpi_refresh_not_found(authenticated_api_client):
    """Test refreshing a non-existent KPI returns 404."""
    url = reverse("kpi-admin-refresh", kwargs={"id": "invalid-id"})
    response = authenticated_api_client.put(
        url,
        {"save_current_as_previous": True},
        format="json",
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_admin_kpi_refresh_only_allows_put(authenticated_api_client, kpi):
    """Test that refresh endpoint only allows PUT, not PATCH."""
    url = reverse("kpi-admin-refresh", kwargs={"id": str(kpi.id)})
    response = authenticated_api_client.patch(
        url,
        {"save_current_as_previous": True},
        format="json",
    )

    assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED


# ============================================================
# Admin API Tests - Available Placements
# ============================================================


@pytest.mark.django_db
def test_admin_available_placements_requires_permission(api_client):
    """Test that available placements requires create_kpi permission."""
    url = reverse("kpi-admin-available-placements")
    response = api_client.get(url)

    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_admin_available_placements_returns_structure(
    authenticated_api_client, main_page, governorate, topic, section
):
    """Test that available placements returns correct structure."""
    url = reverse("kpi-admin-available-placements")
    response = authenticated_api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    assert "main" in data
    assert "governorates" in data
    assert "topics" in data
    assert "sections" in data


@pytest.mark.django_db
def test_admin_available_placements_excludes_full_placements(
    authenticated_api_client, main_page
):
    """Test that available placements excludes placements with 12 KPIs."""
    # Create 12 KPIs for main page
    main_ct = ContentType.objects.get_for_model(MainPage)
    for i in range(12):
        kpi = KPI.objects.create(
            superset_chart_id=str(300 + i),
            name_en=f"KPI {i}",
            name_ar=f"مؤشر {i}",
            icon="home",
        )
        KPIPlacement.objects.create(
            kpi=kpi,
            content_type=main_ct,
            object_id=str(main_page.id),
        )

    url = reverse("kpi-admin-available-placements")
    response = authenticated_api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    assert len(data["main"]) == 0  # Should be excluded


@pytest.mark.django_db
def test_admin_available_placements_includes_available_placements(
    authenticated_api_client, main_page, governorate
):
    """Test that available placements includes placements with less than 12 KPIs."""
    # Create only 5 KPIs for main page
    main_ct = ContentType.objects.get_for_model(MainPage)
    for i in range(5):
        kpi = KPI.objects.create(
            superset_chart_id=str(400 + i),
            name_en=f"KPI {i}",
            name_ar=f"مؤشر {i}",
            icon="home",
        )
        KPIPlacement.objects.create(
            kpi=kpi,
            content_type=main_ct,
            object_id=str(main_page.id),
        )

    url = reverse("kpi-admin-available-placements")
    response = authenticated_api_client.get(url)

    assert response.status_code == status.HTTP_200_OK
    data = response.json()["data"]
    assert len(data["main"]) == 1
    assert data["main"][0]["current_count"] == 5
    assert data["main"][0]["available"] is True
