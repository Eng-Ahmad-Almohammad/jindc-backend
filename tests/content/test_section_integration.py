"""Integration tests for Section API endpoints."""

import pytest
from django.urls import reverse
from rest_framework import status

from content.models import ContentNode


@pytest.mark.django_db
class TestSectionListEndpoint:
    """Integration tests for GET /topics/{id}/sections/."""

    def test_list_sections_for_topic(self, api_client, topic_with_sections):
        """Test listing sections for a specific topic."""
        topic = topic_with_sections["topic"]
        url = reverse("topic-section-list", kwargs={"topic_pk": topic.id})
        response = api_client.get(url)

        assert (
            response.status_code == status.HTTP_200_OK
        ), f"Expected 200, got {response.status_code}: {response.data}"
        assert len(response.data) == 2
        assert all(item["type"] == "section" for item in response.data)

    def test_list_sections_empty(self, api_client, topic):
        """Test listing sections when topic has no sections."""
        url = reverse("topic-section-list", kwargs={"topic_pk": topic.id})
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data == []

    def test_list_sections_nonexistent_topic(self, api_client):
        """Test listing sections for non-existent topic."""
        url = reverse(
            "topic-section-list", kwargs={"topic_pk": "01INVALID00000000000000"}
        )
        response = api_client.get(url)

        # Should return empty list (queryset filters by parent_id)
        assert response.status_code == status.HTTP_200_OK
        assert response.data == []

    def test_list_sections_response_structure(self, api_client, section):
        """Test section list response has correct structure."""
        url = reverse("topic-section-list", kwargs={"topic_pk": section.parent.id})
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        section_data = response.data[0]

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
        assert set(section_data.keys()) == expected_fields


@pytest.mark.django_db
class TestSectionCreateEndpoint:
    """Integration tests for POST /topics/{id}/sections/."""

    def test_create_section_under_topic(self, api_client, topic, section_data):
        """Test creating a section under a topic."""
        url = reverse("topic-section-list", kwargs={"topic_pk": topic.id})
        response = api_client.post(url, section_data, format="json")

        assert (
            response.status_code == status.HTTP_201_CREATED
        ), f"Expected 201, got {response.status_code}: {response.data}"
        assert response.data["name_en"] == section_data["name_en"]
        assert response.data["type"] == "section"
        assert response.data["parent"] == str(topic.id)

        # Verify in database
        section = ContentNode.objects.get(name_en=section_data["name_en"])
        assert section.parent == topic
        assert section.type == "section"

    def test_create_section_under_nonexistent_topic(self, api_client, section_data):
        """Test creating section under non-existent topic returns 404."""
        url = reverse(
            "topic-section-list", kwargs={"topic_pk": "01INVALID00000000000000"}
        )
        response = api_client.post(url, section_data, format="json")

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_create_section_missing_required_fields(self, api_client, topic):
        """Test creating section with missing required fields."""
        url = reverse("topic-section-list", kwargs={"topic_pk": topic.id})
        response = api_client.post(url, {}, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "name_en" in response.data
        assert "name_ar" in response.data

    def test_create_section_with_duplicate_name(
        self, api_client, topic, section, section_data
    ):
        """Test creating section with duplicate name fails."""
        section_data["name_en"] = section.name_en
        section_data["name_ar"] = "قسم جديد"

        url = reverse("topic-section-list", kwargs={"topic_pk": topic.id})
        response = api_client.post(url, section_data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "name_en" in response.data


@pytest.mark.django_db
class TestSectionRetrieveEndpoint:
    """Integration tests for GET /topics/{id}/sections/{id}/."""

    def test_retrieve_section(self, api_client, section):
        """Test retrieving a specific section."""
        url = reverse(
            "topic-section-detail",
            kwargs={"topic_pk": section.parent.id, "pk": section.id},
        )
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["id"] == str(section.id)
        assert response.data["name_en"] == section.name_en
        assert response.data["type"] == "section"

    def test_retrieve_nonexistent_section(self, api_client, topic):
        """Test retrieving non-existent section returns 404."""
        url = reverse(
            "topic-section-detail",
            kwargs={"topic_pk": topic.id, "pk": "01INVALID00000000000000"},
        )
        response = api_client.get(url)

        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestSectionUpdateEndpoint:
    """Integration tests for PUT/PATCH /topics/{id}/sections/{id}/."""

    def test_update_section_partial(self, api_client, section):
        """Test partially updating a section."""
        url = reverse(
            "topic-section-detail",
            kwargs={"topic_pk": section.parent.id, "pk": section.id},
        )
        updated_data = {"name_en": "Updated Section Name"}
        response = api_client.patch(url, updated_data, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["name_en"] == "Updated Section Name"
        assert response.data["name_ar"] == section.name_ar  # Unchanged

        # Verify in database
        section.refresh_from_db()
        assert section.name_en == "Updated Section Name"

    def test_update_section_full(self, api_client, section, section_data):
        """Test fully updating a section."""
        url = reverse(
            "topic-section-detail",
            kwargs={"topic_pk": section.parent.id, "pk": section.id},
        )
        section_data["name_en"] = "Completely Updated"
        response = api_client.put(url, section_data, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["name_en"] == "Completely Updated"

    def test_update_section_to_duplicate_name(self, api_client, topic):
        """Test updating section to duplicate name fails."""
        section1 = ContentNode.objects.create(
            name_en="Section One",
            name_ar="القسم الأول",
            type="section",
            parent=topic,
        )
        section2 = ContentNode.objects.create(
            name_en="Section Two",
            name_ar="القسم الثاني",
            type="section",
            parent=topic,
        )

        url = reverse(
            "topic-section-detail",
            kwargs={"topic_pk": topic.id, "pk": section2.id},
        )
        response = api_client.patch(
            url,
            {"name_en": section1.name_en},
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "name_en" in response.data


@pytest.mark.django_db
class TestSectionDeleteEndpoint:
    """Integration tests for DELETE /topics/{id}/sections/{id}/."""

    def test_delete_section(self, api_client, section):
        """Test deleting a section."""
        section_id = section.id
        url = reverse(
            "topic-section-detail",
            kwargs={"topic_pk": section.parent.id, "pk": section_id},
        )
        response = api_client.delete(url)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not ContentNode.objects.filter(id=section_id).exists()

    def test_delete_section_with_folders(self, api_client, section, folder):
        """Test deleting section also deletes its folders (cascade)."""
        section_id = section.id
        folder_id = folder.id

        url = reverse(
            "topic-section-detail",
            kwargs={"topic_pk": section.parent.id, "pk": section_id},
        )
        response = api_client.delete(url)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not ContentNode.objects.filter(id=section_id).exists()
        assert not ContentNode.objects.filter(id=folder_id).exists()

    def test_delete_nonexistent_section(self, api_client, topic):
        """Test deleting non-existent section returns 404."""
        url = reverse(
            "topic-section-detail",
            kwargs={"topic_pk": topic.id, "pk": "01INVALID00000000000000"},
        )
        response = api_client.delete(url)

        assert response.status_code == status.HTTP_404_NOT_FOUND
