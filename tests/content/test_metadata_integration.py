"""Integration tests for Metadata API endpoints."""

import pytest
from django.urls import reverse
from rest_framework import status

from content.models import SectionMetadata, TopicMetadata
from tests.content.conftest import create_test_csv, create_test_image, create_test_pdf


@pytest.mark.django_db
class TestTopicMetadataEndpoint:
    """Integration tests for Topic Metadata endpoints."""

    def test_create_topic_metadata(self, api_client, topic):
        """Test creating metadata for a topic."""
        url = reverse("topic-metadata-list", kwargs={"topic_pk": topic.id})

        data = {
            "icon": "home",
            "logo": create_test_image("logo.png"),
            "banner": create_test_image("banner.png"),
        }
        response = api_client.post(url, data, format="multipart")

        assert (
            response.status_code == status.HTTP_201_CREATED
        ), f"Expected 201, got {response.status_code}: {response.data}"
        assert "id" in response.data
        assert response.data["node"] == str(topic.id)
        assert response.data["icon"] == "home"

        # Verify in database
        assert TopicMetadata.objects.filter(node=topic).exists()

    def test_create_topic_metadata_with_quality_standards_file(self, api_client, topic):
        """Test creating topic metadata with quality standards PDF."""
        url = reverse("topic-metadata-list", kwargs={"topic_pk": topic.id})

        data = {
            "icon": "settings",
            "logo": create_test_image("logo.png"),
            "banner": create_test_image("banner.png"),
            "quality_standards_file": create_test_pdf("standards.pdf"),
        }
        response = api_client.post(url, data, format="multipart")

        assert response.status_code == status.HTTP_201_CREATED
        assert "quality_standards_file" in response.data
        assert response.data["quality_standards_file"] is not None
        assert response.data["icon"] == "settings"

    def test_create_duplicate_topic_metadata_fails(
        self,
        api_client,
        topic,
        topic_metadata,
    ):
        """Test creating duplicate metadata for same topic fails."""
        url = reverse("topic-metadata-list", kwargs={"topic_pk": topic.id})

        data = {
            "icon": "user",
            "logo": create_test_image("logo.png"),
            "banner": create_test_image("banner.png"),
        }
        response = api_client.post(url, data, format="multipart")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "node" in response.data

    def test_list_topic_metadata(self, api_client, topic, topic_metadata):
        """Test listing metadata for a topic."""
        url = reverse("topic-metadata-list", kwargs={"topic_pk": topic.id})
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1
        assert response.data[0]["node"] == str(topic.id)

    def test_retrieve_topic_metadata(self, api_client, topic, topic_metadata):
        """Test retrieving specific topic metadata."""
        url = reverse(
            "topic-metadata-detail",
            kwargs={"topic_pk": topic.id, "pk": topic_metadata.id},
        )
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["id"] == str(topic_metadata.id)
        assert response.data["node"] == str(topic.id)

    def test_update_topic_metadata(self, api_client, topic, topic_metadata):
        """Test updating topic metadata."""
        url = reverse(
            "topic-metadata-detail",
            kwargs={"topic_pk": topic.id, "pk": topic_metadata.id},
        )

        data = {"quality_standards_file": create_test_pdf("updated_standards.pdf")}
        response = api_client.patch(url, data, format="multipart")

        assert response.status_code == status.HTTP_200_OK
        assert "quality_standards_file" in response.data

        # Verify in database
        topic_metadata.refresh_from_db()
        assert topic_metadata.quality_standards_file

    def test_delete_topic_metadata_forbidden(self, api_client, topic, topic_metadata):
        """Test that deleting topic metadata is not allowed."""
        url = reverse(
            "topic-metadata-detail",
            kwargs={"topic_pk": topic.id, "pk": topic_metadata.id},
        )
        response = api_client.delete(url)

        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
        assert "not allowed" in response.data["detail"].lower()

        # Verify metadata still exists
        assert TopicMetadata.objects.filter(id=topic_metadata.id).exists()

    def test_create_topic_metadata_invalid_icon_name(self, api_client, topic):
        """Test creating topic metadata with invalid icon name fails."""
        url = reverse("topic-metadata-list", kwargs={"topic_pk": topic.id})

        # Try to use invalid icon name (contains invalid characters)
        data = {
            "icon": "invalid icon name!",
            "logo": create_test_image("logo.png"),
            "banner": create_test_image("banner.png"),
        }
        response = api_client.post(url, data, format="multipart")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "icon" in response.data

    def test_create_topic_metadata_oversized_file(self, api_client, topic):
        """Test creating topic metadata with oversized file fails."""
        url = reverse("topic-metadata-list", kwargs={"topic_pk": topic.id})

        # Create a PDF larger than 50MB
        data = {
            "icon": "file",
            "logo": create_test_image("logo.png"),
            "banner": create_test_image("banner.png"),
            "quality_standards_file": create_test_pdf("large.pdf", size_mb=51),
        }
        response = api_client.post(url, data, format="multipart")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "quality_standards_file" in response.data

    def test_create_topic_metadata_for_nonexistent_topic(self, api_client):
        """Test creating metadata for non-existent topic returns 404."""
        url = reverse(
            "topic-metadata-list",
            kwargs={"topic_pk": "01INVALID00000000000000"},
        )

        data = {
            "icon": "home",
            "logo": create_test_image("logo.png"),
            "banner": create_test_image("banner.png"),
        }
        response = api_client.post(url, data, format="multipart")

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_topic_metadata_missing_topic_pk_returns_404(self, api_client):
        """POST without topic_pk should return 404 (no route match)."""
        url = reverse("topic-metadata-list", kwargs={"topic_pk": None})
        response = api_client.post(url, {}, format="json")
        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestSectionMetadataEndpoint:
    """Integration tests for Section Metadata endpoints."""

    def test_create_section_metadata(self, api_client, section):
        """Test creating metadata for a section."""
        url = reverse(
            "section-metadata-list",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
            },
        )

        data = {
            "methodology_en": "English methodology",
            "methodology_ar": "المنهجية بالعربية",
        }
        response = api_client.post(url, data, format="json")

        assert (
            response.status_code == status.HTTP_201_CREATED
        ), f"Expected 201, got {response.status_code}: {response.data}"
        assert "id" in response.data
        assert response.data["node"] == str(section.id)
        assert response.data["methodology_en"] == "English methodology"

        # Verify in database
        assert SectionMetadata.objects.filter(node=section).exists()

    def test_create_section_metadata_with_file(self, api_client, section):
        """Test creating section metadata with metadata file."""
        url = reverse(
            "section-metadata-list",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
            },
        )

        data = {
            "methodology_en": "English methodology",
            "methodology_ar": "المنهجية بالعربية",
            "metadata_file": create_test_pdf("metadata.pdf"),
        }
        response = api_client.post(url, data, format="multipart")

        assert response.status_code == status.HTTP_201_CREATED
        assert "metadata_file" in response.data
        assert response.data["metadata_file"] is not None

    def test_create_section_metadata_with_csv_file(self, api_client, section):
        """Test creating section metadata with CSV file."""
        url = reverse(
            "section-metadata-list",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
            },
        )

        data = {
            "methodology_en": "English methodology",
            "metadata_file": create_test_csv("metadata.csv"),
        }
        response = api_client.post(url, data, format="multipart")

        assert response.status_code == status.HTTP_201_CREATED
        assert "metadata_file" in response.data

    def test_create_duplicate_section_metadata_fails(
        self,
        api_client,
        section,
        section_metadata,
    ):
        """Test creating duplicate metadata for same section fails."""
        url = reverse(
            "section-metadata-list",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
            },
        )

        data = {"methodology_en": "Another methodology"}
        response = api_client.post(url, data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "node" in response.data

    def test_list_section_metadata(self, api_client, section, section_metadata):
        """Test listing metadata for a section."""
        url = reverse(
            "section-metadata-list",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
            },
        )
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1
        assert response.data[0]["node"] == str(section.id)

    def test_retrieve_section_metadata(self, api_client, section, section_metadata):
        """Test retrieving specific section metadata."""
        url = reverse(
            "section-metadata-detail",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
                "pk": section_metadata.id,
            },
        )
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["id"] == str(section_metadata.id)
        assert response.data["node"] == str(section.id)

    def test_update_section_metadata(self, api_client, section, section_metadata):
        """Test updating section metadata."""
        url = reverse(
            "section-metadata-detail",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
                "pk": section_metadata.id,
            },
        )

        data = {"methodology_en": "Updated methodology"}
        response = api_client.patch(url, data, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["methodology_en"] == "Updated methodology"

        # Verify in database
        section_metadata.refresh_from_db()
        assert section_metadata.methodology_en == "Updated methodology"

    def test_delete_section_metadata_forbidden(
        self,
        api_client,
        section,
        section_metadata,
    ):
        """Test that deleting section metadata is not allowed."""
        url = reverse(
            "section-metadata-detail",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
                "pk": section_metadata.id,
            },
        )
        response = api_client.delete(url)

        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
        assert "not allowed" in response.data["detail"].lower()

        # Verify metadata still exists
        assert SectionMetadata.objects.filter(id=section_metadata.id).exists()

    def test_create_section_metadata_invalid_file_type(self, api_client, section):
        """Test creating section metadata with invalid file type fails."""
        url = reverse(
            "section-metadata-list",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
            },
        )

        # Try to upload image as metadata file (should only accept PDF/CSV/Excel)
        data = {"metadata_file": create_test_image("invalid.png")}
        response = api_client.post(url, data, format="multipart")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "metadata_file" in response.data

    def test_create_section_metadata_oversized_file(self, api_client, section):
        """Test creating section metadata with oversized file fails."""
        url = reverse(
            "section-metadata-list",
            kwargs={
                "topic_pk": section.parent.id,
                "section_pk": section.id,
            },
        )

        # Create a PDF larger than 50MB
        data = {"metadata_file": create_test_pdf("large.pdf", size_mb=51)}
        response = api_client.post(url, data, format="multipart")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "metadata_file" in response.data

    def test_section_metadata_missing_ids_returns_404(self, api_client):
        """POST without section identifiers should return 404."""
        url = reverse(
            "section-metadata-list",
            kwargs={"topic_pk": None, "section_pk": None},
        )
        response = api_client.post(url, {}, format="json")
        assert response.status_code == status.HTTP_404_NOT_FOUND
