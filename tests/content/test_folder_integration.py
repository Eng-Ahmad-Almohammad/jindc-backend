"""Integration tests for Folder API endpoints."""

import pytest
from django.urls import reverse
from rest_framework import status

from content.models import ContentNode


@pytest.mark.django_db
class TestFolderListEndpoint:
    """Integration tests for GET /topics/{id}/sections/{id}/folders/."""

    def test_list_folders_for_section(self, api_client, section, folder):
        """Test listing folders for a specific section."""
        url = reverse(
            "section-folder-list",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
            },
        )
        response = api_client.get(url)

        assert (
            response.status_code == status.HTTP_200_OK
        ), f"Expected 200, got {response.status_code}: {response.data}"
        assert len(response.data) == 1
        assert response.data[0]["type"] == "folder"

    def test_list_folders_empty(self, api_client, section):
        """Test listing folders when section has no folders."""
        url = reverse(
            "section-folder-list",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
            },
        )
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data == []

    def test_list_folders_response_structure(self, api_client, section, folder):
        """Test folder list response has correct structure."""
        url = reverse(
            "section-folder-list",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
            },
        )
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        folder_data = response.data[0]

        expected_fields = {
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "type",
            "parent",
            "children_count",
            "kpi_count",
            "has_metadata",
            "created_at",
            "updated_at",
        }
        assert set(folder_data.keys()) == expected_fields


@pytest.mark.django_db
class TestFolderCreateEndpoint:
    """Integration tests for POST /topics/{id}/sections/{id}/folders/."""

    def test_create_folder_under_section(self, api_client, section, folder_data):
        """Test creating a folder under a section."""
        url = reverse(
            "section-folder-list",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
            },
        )
        response = api_client.post(url, folder_data, format="json")

        assert (
            response.status_code == status.HTTP_201_CREATED
        ), f"Expected 201, got {response.status_code}: {response.data}"
        assert response.data["name_en"] == folder_data["name_en"]
        assert response.data["type"] == "folder"
        assert response.data["parent"] == str(section.id)

        # Verify in database
        folder = ContentNode.objects.get(name_en=folder_data["name_en"])
        assert folder.parent == section
        assert folder.type == "folder"

    def test_create_folder_under_nonexistent_section(
        self,
        api_client,
        topic,
        folder_data,
    ):
        """Test creating folder under non-existent section returns 404."""
        url = reverse(
            "section-folder-list",
            kwargs={
                "topic_pk": topic.id,
                "section_pk": "01INVALID00000000000000",
            },
        )
        response = api_client.post(url, folder_data, format="json")

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_create_folder_missing_required_fields(self, api_client, section):
        """Test creating folder with missing required fields."""
        url = reverse(
            "section-folder-list",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
            },
        )
        response = api_client.post(url, {}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "name_en" in response.data
        assert "name_ar" in response.data

    def test_create_folder_with_duplicate_name(
        self,
        api_client,
        section,
        folder,
        folder_data,
    ):
        """Test creating folder with duplicate name fails."""
        folder_data["name_en"] = folder.name_en
        folder_data["name_ar"] = "مجلد جديد"

        url = reverse(
            "section-folder-list",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
            },
        )
        response = api_client.post(url, folder_data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "name_en" in response.data


@pytest.mark.django_db
class TestFolderRetrieveEndpoint:
    """Integration tests for GET /topics/{id}/sections/{id}/folders/{id}/."""

    def test_retrieve_folder(self, api_client, section, folder):
        """Test retrieving a specific folder."""
        url = reverse(
            "section-folder-detail",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
                "pk": folder.id,
            },
        )
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["id"] == str(folder.id)
        assert response.data["name_en"] == folder.name_en
        assert response.data["type"] == "folder"

    def test_retrieve_nonexistent_folder(self, api_client, section):
        """Test retrieving non-existent folder returns 404."""
        url = reverse(
            "section-folder-detail",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
                "pk": "01INVALID00000000000000",
            },
        )
        response = api_client.get(url)

        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestFolderUpdateEndpoint:
    """Integration tests for PUT/PATCH /topics/{id}/sections/{id}/folders/{id}/."""

    def test_update_folder_partial(self, api_client, section, folder):
        """Test partially updating a folder."""
        url = reverse(
            "section-folder-detail",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
                "pk": folder.id,
            },
        )
        updated_data = {"name_en": "Updated Folder Name"}
        response = api_client.patch(url, updated_data, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["name_en"] == "Updated Folder Name"
        assert response.data["name_ar"] == folder.name_ar  # Unchanged

        # Verify in database
        folder.refresh_from_db()
        assert folder.name_en == "Updated Folder Name"

    def test_update_folder_full(self, api_client, section, folder, folder_data):
        """Test fully updating a folder."""
        url = reverse(
            "section-folder-detail",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
                "pk": folder.id,
            },
        )
        folder_data["name_en"] = "Completely Updated"
        response = api_client.put(url, folder_data, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["name_en"] == "Completely Updated"

    def test_update_folder_to_duplicate_name(self, api_client, section):
        """Test updating folder to duplicate name fails."""
        folder1 = ContentNode.objects.create(
            name_en="Folder One",
            name_ar="المجلد الأول",
            type="folder",
            parent=section,
        )
        folder2 = ContentNode.objects.create(
            name_en="Folder Two",
            name_ar="المجلد الثاني",
            type="folder",
            parent=section,
        )

        url = reverse(
            "section-folder-detail",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
                "pk": folder2.id,
            },
        )
        response = api_client.patch(
            url,
            {"name_en": folder1.name_en},
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "name_en" in response.data


@pytest.mark.django_db
class TestFolderDeleteEndpoint:
    """Integration tests for DELETE /topics/{id}/sections/{id}/folders/{id}/."""

    def test_delete_folder(self, api_client, section, folder):
        """Test deleting a folder."""
        folder_id = folder.id
        url = reverse(
            "section-folder-detail",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
                "pk": folder_id,
            },
        )
        response = api_client.delete(url)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not ContentNode.objects.filter(id=folder_id).exists()

    def test_delete_nonexistent_folder(self, api_client, section):
        """Test deleting non-existent folder returns 404."""
        url = reverse(
            "section-folder-detail",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
                "pk": "01INVALID00000000000000",
            },
        )
        response = api_client.delete(url)

        assert response.status_code == status.HTTP_404_NOT_FOUND
