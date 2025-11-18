"""Integration tests for Content Tree view."""

import pytest
from django.urls import reverse
from rest_framework import status

from content.models import ContentNode


@pytest.mark.django_db
class TestContentTreeView:
    """Integration tests for the content tree endpoint."""

    def test_get_full_tree_empty(self, api_client):
        """Test getting full tree when database is empty."""
        url = reverse("content-tree")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert response.data == []

    def test_get_full_tree_with_topics(self, api_client, multiple_topics):
        """Test getting full tree returns all topics."""
        url = reverse("content-tree")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 3
        # Verify basic fields are present
        assert all("id" in item for item in response.data)
        assert all("name_en" in item for item in response.data)

    def test_get_full_tree_nested_structure(self, api_client, topic_with_sections):
        """Test full tree includes nested sections."""
        url = reverse("content-tree")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1

        topic_data = response.data[0]
        assert "sections" in topic_data
        assert len(topic_data["sections"]) == 2
        assert all("id" in section for section in topic_data["sections"])

    def test_get_full_tree_deeply_nested(self, api_client, topic, section, folder):
        """Test full tree includes deeply nested structure (topic > section > folder)."""
        url = reverse("content-tree")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1

        topic_data = response.data[0]
        assert topic_data["id"] == str(topic.id)
        assert len(topic_data["sections"]) == 1

        section_data = topic_data["sections"][0]
        assert section_data["id"] == str(section.id)
        assert len(section_data["folders"]) == 1

        folder_data = section_data["folders"][0]
        assert folder_data["id"] == str(folder.id)

    def test_get_subtree_for_topic(self, api_client, topic, section, folder):
        """Test getting sub-tree for a specific topic node."""
        url = reverse("content-tree")
        response = api_client.get(url, {"node_id": str(topic.id)})

        assert response.status_code == status.HTTP_200_OK
        assert isinstance(response.data, dict)  # Single object, not array
        assert response.data["id"] == str(topic.id)
        assert "sections" in response.data
        assert len(response.data["sections"]) == 1
        assert response.data["sections"][0]["id"] == str(section.id)

    def test_get_subtree_for_section(self, api_client, topic, section, folder):
        """Test getting sub-tree for a specific section node."""
        url = reverse("content-tree")
        response = api_client.get(url, {"node_id": str(section.id)})

        assert response.status_code == status.HTTP_200_OK
        assert isinstance(response.data, dict)  # Single object, not array
        assert response.data["id"] == str(section.id)
        assert "sections" in response.data
        # Sections get nested children too
        assert len(response.data["sections"]) == 0

    def test_get_subtree_for_folder(self, api_client, folder):
        """Test getting sub-tree for a folder node (leaf node)."""
        url = reverse("content-tree")
        response = api_client.get(url, {"node_id": str(folder.id)})

        assert response.status_code == status.HTTP_200_OK
        assert isinstance(response.data, dict)
        assert response.data["id"] == str(folder.id)
        assert "sections" in response.data
        assert len(response.data["sections"]) == 0  # Folders are leaf nodes

    def test_get_subtree_nonexistent_node(self, api_client):
        """Test getting sub-tree for non-existent node returns 404."""
        url = reverse("content-tree")
        response = api_client.get(url, {"node_id": "01INVALID00000000000000"})

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "detail" in response.data

    def test_tree_response_structure(self, api_client, topic, section):
        """Test tree response has correct structure."""
        url = reverse("content-tree")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        topic_data = response.data[0]

        # Check required fields
        expected_fields = {
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "sections",
        }
        assert set(topic_data.keys()) == expected_fields

    def test_tree_only_returns_topics_at_root(self, api_client, topic, section, folder):
        """Test that full tree only returns topics at root level (not orphaned sections/folders)."""
        url = reverse("content-tree")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1
        assert response.data[0]["id"] == str(topic.id)

    def test_tree_with_multiple_levels(self, api_client):
        """Test tree with multiple topics, each with sections and folders."""
        # Create complex hierarchy
        topic1 = ContentNode.objects.create(
            name_en="Topic 1",
            name_ar="موضوع 1",
            type="topic",
        )
        section1 = ContentNode.objects.create(
            name_en="Section 1-1",
            name_ar="قسم 1-1",
            type="section",
            parent=topic1,
        )
        ContentNode.objects.create(
            name_en="Folder 1-1-1",
            name_ar="مجلد 1-1-1",
            type="folder",
            parent=section1,
        )

        topic2 = ContentNode.objects.create(
            name_en="Topic 2",
            name_ar="موضوع 2",
            type="topic",
        )
        ContentNode.objects.create(
            name_en="Section 2-1",
            name_ar="قسم 2-1",
            type="section",
            parent=topic2,
        )

        url = reverse("content-tree")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 2
        assert response.data[0]["id"] == str(topic1.id)
        assert response.data[1]["id"] == str(topic2.id)
        assert len(response.data[0]["sections"]) == 1
        assert len(response.data[0]["sections"][0]["folders"]) == 1
        assert len(response.data[1]["sections"]) == 1

    def test_subtree_isolation(self, api_client):
        """Test that sub-tree for one topic doesn't include other topics."""
        topic1 = ContentNode.objects.create(
            name_en="Topic 1",
            name_ar="موضوع 1",
            type="topic",
        )
        section1 = ContentNode.objects.create(
            name_en="Section 1",
            name_ar="قسم 1",
            type="section",
            parent=topic1,
        )

        topic2 = ContentNode.objects.create(
            name_en="Topic 2",
            name_ar="موضوع 2",
            type="topic",
        )
        ContentNode.objects.create(
            name_en="Section 2",
            name_ar="قسم 2",
            type="section",
            parent=topic2,
        )

        url = reverse("content-tree")
        response = api_client.get(url, {"node_id": str(topic1.id)})

        assert response.status_code == status.HTTP_200_OK
        assert response.data["id"] == str(topic1.id)
        assert len(response.data["sections"]) == 1
        assert response.data["sections"][0]["id"] == str(section1.id)
        # Ensure topic2 is not in the response
        assert str(topic2.id) not in str(response.data)
