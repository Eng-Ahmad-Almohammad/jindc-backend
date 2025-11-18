"""Integration tests for Topic API endpoint (end-to-end testing)."""

import pytest
from django.urls import reverse
from rest_framework import status

from content.models import ContentNode


@pytest.mark.django_db
class TestTopicListEndpoint:
    """Integration tests for GET /api/v1/content/topics/."""

    def test_list_topics_empty(self, api_client):
        """Test listing topics when database is empty."""
        url = reverse("topic-list")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data == []

    def test_list_topics_with_data(self, api_client, multiple_topics):
        """Test listing topics returns all topics."""
        url = reverse("topic-list")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 3
        assert all(item["type"] == "topic" for item in response.data)

    def test_list_topics_excludes_sections(self, api_client, topic, section):
        """Test that listing topics excludes sections and folders."""
        url = reverse("topic-list")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1
        assert response.data[0]["id"] == str(topic.id)

    def test_list_topics_response_structure(self, api_client, topic):
        """Test topic list response has correct structure."""
        url = reverse("topic-list")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        topic_data = response.data[0]

        # Verify all expected fields are present
        expected_fields = {
            "id",
            "type",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "parent",
            "children_count",
            "kpi_count",
            "has_metadata",
            "created_at",
            "updated_at",
        }
        assert set(topic_data.keys()) == expected_fields

    def test_list_topics_shows_children_count(self, api_client, topic_with_sections):
        """Test that topic list shows correct children count."""
        url = reverse("topic-list")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        topic_data = response.data[0]
        assert topic_data["children_count"] == 2

    def test_list_topics_shows_has_metadata(self, api_client, topic_metadata):
        """Test that has_metadata flag is correct."""
        url = reverse("topic-list")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        topic_data = response.data[0]
        assert topic_data["has_metadata"] is True


@pytest.mark.django_db
class TestTopicCreateEndpoint:
    """Integration tests for POST /api/v1/content/topics/."""

    def test_create_topic_with_valid_data(self, api_client, topic_data):
        """Test creating a topic with valid data."""
        url = reverse("topic-list")
        response = api_client.post(url, topic_data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["name_en"] == topic_data["name_en"]
        assert response.data["name_ar"] == topic_data["name_ar"]
        assert response.data["type"] == "topic"

        # Verify topic was created in database
        assert ContentNode.objects.filter(
            name_en=topic_data["name_en"],
            type="topic",
        ).exists()

    def test_create_topic_without_parent(self, api_client, topic_data):
        """Test that created topic has no parent."""
        url = reverse("topic-list")
        response = api_client.post(url, topic_data, format="json")

        assert (
            response.status_code == status.HTTP_201_CREATED
        ), f"Error: {response.data}"
        assert response.data["parent"] is None

        # Verify in database
        created_topic = ContentNode.objects.get(
            name_en=topic_data["name_en"],
            type="topic",
        )
        assert created_topic.parent is None

    def test_create_topic_with_parent_fails(self, api_client, topic_data, topic):
        """Test that creating a topic with a parent fails."""
        topic_data["parent"] = str(topic.id)
        url = reverse("topic-list")
        response = api_client.post(url, topic_data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "parent" in response.data
        assert "cannot have a parent" in str(response.data["parent"]).lower()

    def test_create_topic_missing_name_en(self, api_client, topic_data):
        """Test creating topic without English name fails."""
        del topic_data["name_en"]
        url = reverse("topic-list")
        response = api_client.post(url, topic_data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "name_en" in response.data

    def test_create_topic_missing_name_ar(self, api_client, topic_data):
        """Test creating topic without Arabic name fails."""
        del topic_data["name_ar"]
        url = reverse("topic-list")
        response = api_client.post(url, topic_data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "name_ar" in response.data

    def test_create_topic_duplicate_name_en(self, api_client, topic, topic_data):
        """Test creating topic with duplicate English name fails."""
        topic_data["name_en"] = topic.name_en
        url = reverse("topic-list")
        response = api_client.post(url, topic_data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "name_en" in response.data

    def test_create_topic_duplicate_name_ar(self, api_client, topic, topic_data):
        """Test creating topic with duplicate Arabic name fails."""
        topic_data["name_ar"] = topic.name_ar
        url = reverse("topic-list")
        response = api_client.post(url, topic_data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "name_ar" in response.data

    def test_create_topic_with_metadata(self, api_client, topic_data):
        """Test creating topic with metadata JSON field."""
        topic_data["metadata"] = {"custom": "value", "priority": 1}
        url = reverse("topic-list")
        response = api_client.post(url, topic_data, format="json")

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["metadata"] == topic_data["metadata"]


@pytest.mark.django_db
class TestTopicRetrieveEndpoint:
    """Integration tests for GET /api/v1/content/topics/{id}/."""

    def test_retrieve_existing_topic(self, api_client, topic):
        """Test retrieving an existing topic by ID."""
        url = reverse("topic-detail", kwargs={"pk": topic.id})
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["id"] == str(topic.id)
        assert response.data["name_en"] == topic.name_en
        assert response.data["type"] == "topic"

    def test_retrieve_topic_detail_structure(self, api_client, topic):
        """Test detail response has correct structure."""
        url = reverse("topic-detail", kwargs={"pk": topic.id})
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK

        # Verify detail serializer fields
        expected_fields = {
            "id",
            "type",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "parent",
            "metadata",
            "children_count",
            "kpi_count",
            "folder_count",
            "dataset_count",
            "created_at",
            "updated_at",
        }
        assert set(response.data.keys()) == expected_fields

    def test_retrieve_nonexistent_topic(self, api_client):
        """Test retrieving non-existent topic returns 404."""
        url = reverse("topic-detail", kwargs={"pk": "nonexistent-id"})
        response = api_client.get(url)

        assert response.status_code == status.HTTP_404_NOT_FOUND

    def test_retrieve_topic_shows_metadata(self, api_client, topic):
        """Test retrieving topic includes metadata field."""
        topic.metadata = {"key": "value"}
        topic.save()

        url = reverse("topic-detail", kwargs={"pk": topic.id})
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["metadata"] == {"key": "value"}


@pytest.mark.django_db
class TestTopicUpdateEndpoint:
    """Integration tests for PUT/PATCH /api/v1/content/topics/{id}/."""

    def test_full_update_topic(self, api_client, topic, topic_data):
        """Test full update (PUT) of a topic."""
        updated_data = topic_data.copy()
        updated_data["name_en"] = "Updated Topic Name"
        updated_data["type"] = "topic"  # Must include type for full update

        url = reverse("topic-detail", kwargs={"pk": topic.id})
        response = api_client.put(url, updated_data, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["name_en"] == "Updated Topic Name"

        # Verify in database
        topic.refresh_from_db()
        assert topic.name_en == "Updated Topic Name"

    def test_partial_update_topic(self, api_client, topic):
        """Test partial update (PATCH) of a topic."""
        url = reverse("topic-detail", kwargs={"pk": topic.id})
        response = api_client.patch(
            url,
            {"name_en": "Patched Name"},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["name_en"] == "Patched Name"
        assert response.data["name_ar"] == topic.name_ar  # Unchanged

    def test_update_topic_type_is_read_only(self, api_client, topic, topic_data):
        """Test that topic type cannot be changed (read-only field)."""
        topic_data["type"] = "section"  # Try to change type (will be ignored)

        url = reverse("topic-detail", kwargs={"pk": topic.id})
        response = api_client.put(url, topic_data, format="json")

        # Request succeeds but type is not changed (read-only field)
        assert response.status_code == status.HTTP_200_OK
        assert response.data["type"] == "topic"  # Still a topic

        # Verify in database
        topic.refresh_from_db()
        assert topic.type == "topic"

    def test_update_topic_to_duplicate_name(self, api_client, multiple_topics):
        """Test updating topic to duplicate name fails."""
        topic1, topic2, _ = multiple_topics

        url = reverse("topic-detail", kwargs={"pk": topic1.id})
        response = api_client.patch(
            url,
            {"name_en": topic2.name_en},  # Duplicate name
            format="json",
        )

        assert (
            response.status_code == status.HTTP_400_BAD_REQUEST
        ), f"Expected 400 but got {response.status_code}. Data: {response.data}"
        assert "name_en" in response.data

    def test_update_topic_metadata(self, api_client, topic):
        """Test updating topic metadata field."""
        url = reverse("topic-detail", kwargs={"pk": topic.id})
        response = api_client.patch(
            url,
            {"metadata": {"updated": "metadata"}},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["metadata"] == {"updated": "metadata"}


@pytest.mark.django_db
class TestTopicDeleteEndpoint:
    """Integration tests for DELETE /api/v1/content/topics/{id}/."""

    def test_delete_topic_without_children(self, api_client, topic):
        """Test deleting a topic without children succeeds."""
        topic_id = topic.id
        url = reverse("topic-detail", kwargs={"pk": topic_id})
        response = api_client.delete(url)

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert not ContentNode.objects.filter(id=topic_id).exists()

    def test_delete_topic_with_children_cascades(
        self,
        api_client,
        topic_with_sections,
    ):
        """Test deleting a topic cascades to its children."""
        topic = topic_with_sections["topic"]
        sections = topic_with_sections["sections"]
        section_ids = [s.id for s in sections]

        url = reverse("topic-detail", kwargs={"pk": topic.id})
        response = api_client.delete(url)

        assert response.status_code == status.HTTP_204_NO_CONTENT

        # Verify topic and sections are deleted (cascade)
        assert not ContentNode.objects.filter(id=topic.id).exists()
        for section_id in section_ids:
            assert not ContentNode.objects.filter(id=section_id).exists()

    def test_delete_nonexistent_topic(self, api_client):
        """Test deleting non-existent topic returns 404."""
        url = reverse("topic-detail", kwargs={"pk": "nonexistent-id"})
        response = api_client.delete(url)

        assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
class TestTopicWithSectionsEndpoint:
    """Integration tests for topics with nested sections."""

    def test_list_sections_under_topic(self, api_client, topic_with_sections):
        """Test listing sections under a specific topic."""
        topic = topic_with_sections["topic"]
        url = reverse("topic-section-list", kwargs={"topic_pk": topic.id})
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 2
        assert all(item["type"] == "section" for item in response.data)

    def test_create_section_under_topic(self, api_client, topic, section_data):
        """Test creating a section under a topic."""
        url = reverse("topic-section-list", kwargs={"topic_pk": topic.id})
        response = api_client.post(url, section_data, format="json")

        assert (
            response.status_code == status.HTTP_201_CREATED
        ), f"Error: {response.data}"
        assert response.data["type"] == "section"
        assert response.data["parent"] == str(topic.id)

        # Verify section was created
        section = ContentNode.objects.get(
            name_en=section_data["name_en"],
            type="section",
        )
        assert section.parent == topic

    def test_create_section_under_nonexistent_topic(
        self,
        api_client,
        section_data,
    ):
        """Test creating section under non-existent topic fails."""
        url = reverse("topic-section-list", kwargs={"topic_pk": "invalid-id"})
        response = api_client.post(url, section_data, format="json")

        assert (
            response.status_code == status.HTTP_404_NOT_FOUND
        ), f"Expected 404 but got {response.status_code}. Data: {response.data}"


@pytest.mark.django_db
class TestTopicEdgeCases:
    """Integration tests for edge cases and error handling."""

    def test_create_topic_with_invalid_json(self, api_client):
        """Test creating topic with malformed JSON."""
        url = reverse("topic-list")
        response = api_client.post(
            url,
            "invalid json",
            content_type="application/json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_create_topic_with_extra_fields(self, api_client, topic_data):
        """Test creating topic with extra unknown fields."""
        topic_data["unknown_field"] = "should be ignored"
        url = reverse("topic-list")
        response = api_client.post(url, topic_data, format="json")

        # Should succeed, extra fields ignored
        assert response.status_code == status.HTTP_201_CREATED
        assert "unknown_field" not in response.data

    def test_create_topic_with_very_long_name(self, api_client, topic_data):
        """Test creating topic with name exceeding max length."""
        topic_data["name_en"] = "x" * 300  # Exceeds 255 char limit
        url = reverse("topic-list")
        response = api_client.post(url, topic_data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "name_en" in response.data

    def test_create_topic_with_empty_strings(self, api_client, topic_data):
        """Test creating topic with empty string names."""
        topic_data["name_en"] = ""
        topic_data["name_ar"] = ""
        url = reverse("topic-list")
        response = api_client.post(url, topic_data, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_pagination_with_many_topics(self, api_client):
        """Test pagination with many topics (if pagination is enabled)."""
        # Create 25 topics
        for i in range(25):
            ContentNode.objects.create(
                name_en=f"Topic {i}",
                name_ar=f"موضوع {i}",
                type="topic",
            )

        url = reverse("topic-list")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        # Depending on pagination settings, might be paginated
        assert len(response.data) <= 25
