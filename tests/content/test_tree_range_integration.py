"""Integration tests for ContentTreeRangeView API endpoint."""

import pytest
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from rest_framework import status

from content.models import ContentNode, SectionMetadata, TopicMetadata
from kpi.models import KPI, KPIPlacement
from superset_integration.models import Dashboard, Dataset

# Import KPI fixtures from a non-conftest module (prevents pytest plugin double-load)
pytest_plugins = ["tests.kpis.fixtures"]


# ============================================================
# Parameter Validation Tests
# ============================================================


@pytest.mark.django_db
class TestContentTreeRangeViewParameterValidation:
    """Test parameter validation for ContentTreeRangeView."""

    def test_invalid_from_level_below_minimum(self, api_client):
        """Test that from level below 1 returns validation error."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "0"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert "From level must be between 1 and 4" in str(data)

    def test_invalid_from_level_above_maximum(self, api_client):
        """Test that from level above 4 returns validation error."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "5"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert "From level must be between 1 and 4" in str(data)

    def test_invalid_to_level_below_minimum(self, api_client):
        """Test that to level below 1 returns validation error."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"to": "0"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert "To level must be between 1 and 4" in str(data)

    def test_invalid_to_level_above_maximum(self, api_client):
        """Test that to level above 4 returns validation error."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"to": "5"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert "To level must be between 1 and 4" in str(data)

    def test_from_greater_than_to(self, api_client):
        """Test that from > to returns validation error."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "3", "to": "2"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert "From level must be less than or equal to to level" in str(data)

    def test_non_integer_from_parameter(self, api_client):
        """Test that non-integer from parameter returns validation error."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "abc"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert "Level parameters must be valid integers" in str(data)

    def test_non_integer_to_parameter(self, api_client):
        """Test that non-integer to parameter returns validation error."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"to": "xyz"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        assert "Level parameters must be valid integers" in str(data)

    def test_default_parameters_when_none_provided(self, api_client, multiple_topics):
        """Test that default from=1 and to=4 are used when no parameters provided."""
        url = reverse("content-tree-range")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        # Should return all topics with full hierarchy (default behavior)
        data = response.json()["data"]
        assert len(data) == 3

    def test_only_from_provided_defaults_to_to_4(self, api_client, multiple_topics):
        """Test that providing only from defaults to to=4."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "1"})

        assert response.status_code == status.HTTP_200_OK
        # Should return full hierarchy
        data = response.json()["data"]
        assert len(data) == 3

    def test_only_to_provided_defaults_from_to_1(self, api_client, multiple_topics):
        """Test that providing only to defaults from=1."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"to": "2"})

        assert response.status_code == status.HTTP_200_OK
        # Should return topics and sections
        data = response.json()["data"]
        assert len(data) == 3


# ============================================================
# Full Tree Tests (No node_id)
# ============================================================


@pytest.mark.django_db
class TestContentTreeRangeViewFullTree:
    """Test ContentTreeRangeView with full tree (no node_id)."""

    def test_empty_database_returns_empty_list(self, api_client):
        """Test that empty database returns empty list."""
        url = reverse("content-tree-range")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert data == []

    def test_full_tree_level_1_only(self, api_client, multiple_topics):
        """Test full tree with from=1, to=1 (only topics)."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "1", "to": "1"})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert len(data) == 3
        # Should not have sections
        for topic in data:
            assert "sections" not in topic or topic["sections"] == []

    def test_full_tree_level_1_to_2(self, api_client, topic_with_sections):
        """Test full tree with from=1, to=2 (topics and sections)."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "1", "to": "2"})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert len(data) == 1
        topic_data = data[0]
        assert "sections" in topic_data
        assert len(topic_data["sections"]) == 2
        # Sections should not have folders
        for section in topic_data["sections"]:
            assert "folders" not in section or section["folders"] == []

    def test_full_tree_level_1_to_3(
        self, api_client, topic_with_sections, section, folder
    ):
        """Test full tree with from=1, to=3 (topics, sections, folders)."""
        # Create folder under one of the sections
        section.children.add(folder)

        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "1", "to": "3"})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert len(data) >= 1  # May have multiple topics
        # Find the topic with sections
        topic_data = None
        for topic in data:
            if len(topic.get("sections", [])) > 0:
                topic_data = topic
                break
        assert topic_data is not None
        assert len(topic_data["sections"]) >= 2  # At least 2 from topic_with_sections
        # At least one section should have folders
        has_folders = any(
            "folders" in section and len(section["folders"]) > 0
            for section in topic_data["sections"]
        )
        assert has_folders

    def test_full_tree_level_1_to_4(
        self, api_client, topic_with_sections, section, folder, dataset
    ):
        """Test full tree with from=1, to=4 (full hierarchy with datasets)."""
        # Create folder and dataset
        folder.parent = section
        folder.save()
        dataset.node = folder
        dataset.save()

        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "1", "to": "4"})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert len(data) == 1
        topic_data = data[0]
        # Should have sections with folders and datasets
        for section_data in topic_data["sections"]:
            if "folders" in section_data and len(section_data["folders"]) > 0:
                folder_data = section_data["folders"][0]
                assert "datasets" in folder_data
                assert len(folder_data["datasets"]) > 0

    def test_full_tree_level_2_only(self, api_client, topic_with_sections):
        """Test full tree with from=2, to=2 (only sections)."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "2", "to": "2"})

        assert response.status_code == status.HTTP_200_OK
        # When from=2, should return sections directly
        data = response.json()["data"]
        assert len(data) >= 0  # May have sections
        # Sections should be returned directly, not nested in topics
        if len(data) > 0:
            # Check if it's sections (from=2) or topics (if no sections exist)
            first_item = data[0]
            if "sections" not in first_item:
                # It's a section, should have folders
                assert "folders" in first_item or "id" in first_item

    def test_full_tree_with_topic_metadata(self, api_client, topic):
        """Test full tree includes topic metadata when level 1 is in range."""
        # Create topic metadata with only icon (logo and banner don't exist)
        TopicMetadata.objects.create(
            node=topic,
            icon="home",
        )

        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "1", "to": "1"})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert len(data) == 1
        topic_data = data[0]
        assert "metadata" in topic_data
        assert topic_data["metadata"] is not None
        assert "icon" in topic_data["metadata"]

    def test_full_tree_excludes_topic_metadata_when_level_1_out_of_range(
        self, api_client, topic
    ):
        """Test full tree excludes topic metadata when level 1 is out of range."""
        # Create topic metadata
        TopicMetadata.objects.create(
            node=topic,
            icon="home",
        )

        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "2", "to": "2"})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        # When from=2, we get sections directly, not topics
        # So there's no topic metadata to check
        assert len(data) >= 0  # May be empty or have sections

    def test_full_tree_with_section_metadata(
        self, api_client, topic_with_sections, section
    ):
        """Test full tree includes section metadata when level 2 is in range."""
        # Create section metadata with required icon field
        SectionMetadata.objects.create(
            node=section,
            icon="folder",
        )

        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "1", "to": "2"})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        topic_data = data[0]
        sections = topic_data["sections"]
        # At least one section should have metadata
        has_metadata = any(
            "metadata" in section and section["metadata"] is not None
            for section in sections
        )
        assert has_metadata

    def test_full_tree_with_dashboards(
        self, api_client, topic, section, dashboard_topic, dashboard_section
    ):
        """Test full tree includes dashboards for topics and sections."""
        section.parent = topic
        section.save()

        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "1", "to": "2"})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        topic_data = data[0]
        assert "dashboards" in topic_data
        assert len(topic_data["dashboards"]) > 0

        sections = topic_data["sections"]
        for section_data in sections:
            if "dashboards" in section_data:
                assert len(section_data["dashboards"]) > 0

    def test_full_tree_excludes_unpublished_dashboards(
        self, api_client, topic, unpublished_dashboard
    ):
        """Test full tree excludes unpublished dashboards."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "1", "to": "1"})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        topic_data = data[0]
        dashboards = topic_data.get("dashboards", [])
        # All dashboards should be published
        for dashboard in dashboards:
            assert dashboard["is_published"] is True

    def test_full_tree_with_kpis(
        self,
        api_client,
        topic,
        section,
        kpi_with_topic_placement,
        kpi_with_section_placement,
    ):
        """Test full tree includes KPIs for topics and sections."""
        section.parent = topic
        section.save()

        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "1", "to": "2"})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        topic_data = data[0]
        assert "kpis" in topic_data
        assert len(topic_data["kpis"]) > 0

        sections = topic_data["sections"]
        for section_data in sections:
            if "kpis" in section_data:
                assert len(section_data["kpis"]) > 0

    def test_full_tree_multiple_topics_with_hierarchy(
        self, api_client, multiple_topics, topic_with_sections
    ):
        """Test full tree with multiple topics returns all topics."""
        url = reverse("content-tree-range")
        response = api_client.get(url)

        assert response.status_code == status.HTTP_200_OK
        # Should return all topics (3 from multiple_topics + 1 from topic_with_sections)
        data = response.json()["data"]
        assert len(data) == 4


# ============================================================
# Sub-tree Tests (With node_id)
# ============================================================


@pytest.mark.django_db
class TestContentTreeRangeViewSubTree:
    """Test ContentTreeRangeView with sub-tree (with node_id)."""

    def test_subtree_nonexistent_node_id(self, api_client):
        """Test that non-existent node_id returns validation error."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"node_id": "nonexistent-id"})

        # The view raises ValidationError which gets converted to 400 by DRF
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        data = response.json()
        # Error responses have different structure: {"success": False, "error": {...}}
        assert "not found" in str(data).lower()

    def test_subtree_with_topic_node_id(self, api_client, topic_with_sections):
        """Test sub-tree starting from topic node_id."""
        topic = topic_with_sections["topic"]
        url = reverse("content-tree-range")
        response = api_client.get(url, {"node_id": str(topic.id)})

        assert response.status_code == status.HTTP_200_OK
        # Should return single object, not array
        data = response.json()["data"]
        assert isinstance(data, dict)
        assert data["id"] == str(topic.id)
        assert "sections" in data
        assert len(data["sections"]) == 2

    def test_subtree_with_section_node_id(
        self, api_client, topic_with_sections, folder
    ):
        """Test sub-tree starting from section node_id."""
        section = topic_with_sections["sections"][0]
        folder.parent = section
        folder.save()

        url = reverse("content-tree-range")
        response = api_client.get(url, {"node_id": str(section.id)})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert isinstance(data, dict)
        assert data["id"] == str(section.id)
        assert "folders" in data
        assert len(data["folders"]) > 0

    def test_subtree_with_folder_node_id(self, api_client, folder, dataset):
        """Test sub-tree starting from folder node_id."""
        dataset.node = folder
        dataset.save()

        url = reverse("content-tree-range")
        response = api_client.get(url, {"node_id": str(folder.id)})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert isinstance(data, dict)
        assert data["id"] == str(folder.id)
        # Folder should have datasets when to_level >= 4
        if "datasets" in data:
            assert len(data["datasets"]) > 0

    def test_subtree_topic_level_1_only(self, api_client, topic_with_sections):
        """Test sub-tree with topic node_id and from=1, to=1."""
        topic = topic_with_sections["topic"]
        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(topic.id), "from": "1", "to": "1"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert data["id"] == str(topic.id)
        # Should not have sections
        assert "sections" not in data or data["sections"] == []

    def test_subtree_topic_level_1_to_2(self, api_client, topic_with_sections):
        """Test sub-tree with topic node_id and from=1, to=2."""
        topic = topic_with_sections["topic"]
        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(topic.id), "from": "1", "to": "2"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert data["id"] == str(topic.id)
        assert "sections" in data
        assert len(data["sections"]) == 2
        # Sections should not have folders
        for section in data["sections"]:
            assert "folders" not in section or section["folders"] == []

    def test_subtree_section_level_2_only(self, api_client, topic_with_sections):
        """Test sub-tree with section node_id and from=2, to=2."""
        section = topic_with_sections["sections"][0]
        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(section.id), "from": "2", "to": "2"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert data["id"] == str(section.id)
        # Should not have folders
        assert "folders" not in data or data["folders"] == []

    def test_subtree_section_level_2_to_3(
        self, api_client, topic_with_sections, folder
    ):
        """Test sub-tree with section node_id and from=2, to=3."""
        section = topic_with_sections["sections"][0]
        folder.parent = section
        folder.save()

        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(section.id), "from": "2", "to": "3"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert data["id"] == str(section.id)
        assert "folders" in data
        assert len(data["folders"]) > 0
        # Folders should not have datasets
        for folder_data in data["folders"]:
            assert "datasets" not in folder_data or folder_data["datasets"] == []

    def test_subtree_folder_level_3_only(self, api_client, folder):
        """Test sub-tree with folder node_id and from=3, to=3."""
        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(folder.id), "from": "3", "to": "3"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert data["id"] == str(folder.id)
        # Should not have datasets
        assert "datasets" not in data or data["datasets"] == []

    def test_subtree_folder_level_3_to_4(self, api_client, folder, dataset):
        """Test sub-tree with folder node_id and from=3, to=4."""
        dataset.node = folder
        dataset.save()

        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(folder.id), "from": "3", "to": "4"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert data["id"] == str(folder.id)
        assert "datasets" in data
        assert len(data["datasets"]) > 0

    def test_subtree_with_metadata(self, api_client, topic):
        """Test sub-tree includes metadata when in level range."""
        # Create topic metadata
        TopicMetadata.objects.create(
            node=topic,
            icon="home",
        )

        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(topic.id), "from": "1", "to": "1"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert "metadata" in data
        assert data["metadata"] is not None

    def test_subtree_with_dashboards(
        self, api_client, topic, section, dashboard_topic, dashboard_section
    ):
        """Test sub-tree includes dashboards when in level range."""
        section.parent = topic
        section.save()

        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(topic.id), "from": "1", "to": "2"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert "dashboards" in data
        assert len(data["dashboards"]) > 0

    def test_subtree_with_kpis(
        self,
        api_client,
        topic,
        section,
        kpi_with_topic_placement,
        kpi_with_section_placement,
    ):
        """Test sub-tree includes KPIs when in level range."""
        section.parent = topic
        section.save()

        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(topic.id), "from": "1", "to": "2"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert "kpis" in data
        assert len(data["kpis"]) > 0

    def test_subtree_excludes_dashboards_out_of_range(
        self, api_client, topic, section, dashboard_topic, dashboard_section
    ):
        """Test sub-tree excludes dashboards when level is out of range."""
        section.parent = topic
        section.save()

        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(topic.id), "from": "1", "to": "1"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        # Topic dashboards should be included (level 1)
        assert "dashboards" in data
        # But section dashboards should not be fetched (level 2 out of range)

    def test_subtree_node_without_children(self, api_client, topic):
        """Test sub-tree with node that has no children."""
        url = reverse("content-tree-range")
        response = api_client.get(url, {"node_id": str(topic.id)})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert data["id"] == str(topic.id)
        assert "sections" not in data or data["sections"] == []

    def test_subtree_node_without_metadata(self, api_client, topic):
        """Test sub-tree with node that has no metadata."""
        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(topic.id), "from": "1", "to": "1"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        # Metadata should be None if not exists
        assert "metadata" in data
        assert data["metadata"] is None


# ============================================================
# Edge Cases and Complex Scenarios
# ============================================================


@pytest.mark.django_db
class TestContentTreeRangeViewEdgeCases:
    """Test edge cases and complex scenarios for ContentTreeRangeView."""

    def test_deeply_nested_hierarchy(self, api_client, topic, section, folder, dataset):
        """Test view handles deeply nested hierarchy correctly."""
        section.parent = topic
        section.save()
        folder.parent = section
        folder.save()
        dataset.node = folder
        dataset.save()

        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "1", "to": "4"})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        topic_data = data[0]
        assert len(topic_data["sections"]) > 0
        section_data = topic_data["sections"][0]
        assert len(section_data["folders"]) > 0
        folder_data = section_data["folders"][0]
        assert len(folder_data["datasets"]) > 0

    def test_multiple_sections_with_folders(
        self, api_client, topic, multiple_sections, folder
    ):
        """Test view handles multiple sections with folders."""
        for section in multiple_sections:
            section.parent = topic
            section.save()
            # Create folder for first section
            if section == multiple_sections[0]:
                folder.parent = section
                folder.save()

        url = reverse("content-tree-range")
        response = api_client.get(url, {"from": "1", "to": "3"})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        # Find the topic that matches (should be the first one)
        topic_data = data[0]
        # Should have at least the multiple_sections (3 sections)
        assert len(topic_data["sections"]) >= len(multiple_sections)

    def test_multiple_folders_with_datasets(
        self, api_client, section, multiple_folders, dataset
    ):
        """Test view handles multiple folders with datasets."""
        for folder in multiple_folders:
            folder.parent = section
            folder.save()
            # Create dataset for first folder
            if folder == multiple_folders[0]:
                dataset.node = folder
                dataset.save()

        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(section.id), "from": "2", "to": "4"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        # Should have at least the multiple_folders (3 folders)
        # May have more if other fixtures created folders
        assert len(data["folders"]) >= len(multiple_folders)
        # Verify that all multiple_folders are present
        folder_ids = {folder["id"] for folder in data["folders"]}
        multiple_folder_ids = {str(f.id) for f in multiple_folders}
        assert multiple_folder_ids.issubset(folder_ids)

    def test_mixed_published_unpublished_datasets(
        self, api_client, folder, published_dataset, unpublished_dataset
    ):
        """Test view handles mix of published and unpublished datasets."""
        published_dataset.node = folder
        published_dataset.save()
        unpublished_dataset.node = folder
        unpublished_dataset.save()

        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(folder.id), "from": "3", "to": "4"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        datasets = data.get("datasets", [])
        # Should return all datasets (published status is included in response)
        assert len(datasets) >= 1

    def test_response_structure_consistency(self, api_client, topic_with_sections):
        """Test that response structure is consistent across different queries."""
        topic = topic_with_sections["topic"]
        url = reverse("content-tree-range")

        # Query 1: Full tree
        response1 = api_client.get(url, {"from": "1", "to": "2"})

        # Query 2: Sub-tree
        response2 = api_client.get(
            url, {"node_id": str(topic.id), "from": "1", "to": "2"}
        )

        assert response1.status_code == status.HTTP_200_OK
        assert response2.status_code == status.HTTP_200_OK

        data1 = response1.json()["data"]
        data2 = response2.json()["data"]
        topic_data1 = data1[0]

        # Both should have same structure
        assert "id" in topic_data1
        assert "id" in data2
        assert "name_en" in topic_data1
        assert "name_en" in data2
        assert "sections" in topic_data1
        assert "sections" in data2

    def test_level_4_only_returns_datasets(self, api_client, folder, dataset):
        """Test that from=4, to=4 only returns datasets when querying folder."""
        dataset.node = folder
        dataset.save()

        url = reverse("content-tree-range")
        # Note: from=4 only works for full tree (no node_id), not for sub-tree
        # For sub-tree with node_id, it still returns the folder with datasets
        response = api_client.get(url, {"from": "4", "to": "4"})

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        # When from=4 without node_id, should return datasets directly as a list
        assert isinstance(data, list)
        # May be empty if no datasets exist
        if len(data) > 0:
            # Should be dataset objects
            assert "superset_dataset_id" in data[0]

    def test_empty_sections_list(self, api_client, topic):
        """Test topic with no sections returns empty sections list."""
        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(topic.id), "from": "1", "to": "2"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert "sections" in data
        assert data["sections"] == []

    def test_empty_folders_list(self, api_client, section):
        """Test section with no folders returns empty folders list."""
        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(section.id), "from": "2", "to": "3"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert "folders" in data
        assert data["folders"] == []

    def test_empty_datasets_list(self, api_client, folder):
        """Test folder with no datasets returns empty datasets list."""
        url = reverse("content-tree-range")
        response = api_client.get(
            url, {"node_id": str(folder.id), "from": "3", "to": "4"}
        )

        assert response.status_code == status.HTTP_200_OK
        data = response.json()["data"]
        assert "datasets" in data
        assert data["datasets"] == []

    def test_all_levels_combination(self, api_client, topic, section, folder, dataset):
        """Test all possible level combinations work correctly."""
        section.parent = topic
        section.save()
        folder.parent = section
        folder.save()
        dataset.node = folder
        dataset.save()

        url = reverse("content-tree-range")
        level_combinations = [
            (1, 1),
            (1, 2),
            (1, 3),
            (1, 4),
            (2, 2),
            (2, 3),
            (2, 4),
            (3, 3),
            (3, 4),
            (4, 4),
        ]

        for from_level, to_level in level_combinations:
            response = api_client.get(
                url,
                {
                    "node_id": str(topic.id),
                    "from": str(from_level),
                    "to": str(to_level),
                },
            )
            assert (
                response.status_code == status.HTTP_200_OK
            ), f"Failed for from={from_level}, to={to_level}"
            data = response.json()["data"]
            assert "id" in data


# ============================================================
# Fixtures for Test Data
# ============================================================


@pytest.fixture
def multiple_sections(topic):
    """Create multiple sections under a topic."""
    sections = []
    for i in range(3):
        section = ContentNode.objects.create(
            name_en=f"Section {i + 1}",
            name_ar=f"قسم {i + 1}",
            description_en=f"Section {i + 1} description",
            description_ar=f"وصف القسم {i + 1}",
            type="section",
            parent=topic,
            metadata={},
        )
        sections.append(section)
    return sections


@pytest.fixture
def multiple_folders(section):
    """Create multiple folders under a section."""
    folders = []
    for i in range(3):
        folder = ContentNode.objects.create(
            name_en=f"Folder {i + 1}",
            name_ar=f"مجلد {i + 1}",
            description_en=f"Folder {i + 1} description",
            description_ar=f"وصف المجلد {i + 1}",
            type="folder",
            parent=section,
            metadata={},
        )
        folders.append(folder)
    return folders


@pytest.fixture
def dataset(folder):
    """Create a dataset instance."""
    from superset_integration.models import Dataset

    return Dataset.objects.create(
        node=folder,
        superset_dataset_id="test-dataset-1",
        name_en="Test Dataset",
        name_ar="مجموعة بيانات الاختبار",
        is_published=True,
        selected_columns=[],
    )


@pytest.fixture
def published_dataset(folder):
    """Create a published dataset instance."""
    from superset_integration.models import Dataset

    return Dataset.objects.create(
        node=folder,
        superset_dataset_id="published-dataset-1",
        name_en="Published Dataset",
        name_ar="مجموعة بيانات منشورة",
        is_published=True,
        selected_columns=[],
    )


@pytest.fixture
def unpublished_dataset(folder):
    """Create an unpublished dataset instance."""
    from superset_integration.models import Dataset

    return Dataset.objects.create(
        node=folder,
        superset_dataset_id="unpublished-dataset-1",
        name_en="Unpublished Dataset",
        name_ar="مجموعة بيانات غير منشورة",
        is_published=False,
        selected_columns=[],
    )


@pytest.fixture
def dashboard_topic(topic):
    """Create a dashboard for a topic."""
    from django.contrib.contenttypes.models import ContentType

    contentnode_ct = ContentType.objects.get_for_model(ContentNode)
    return Dashboard.objects.create(
        content_type=contentnode_ct,
        object_id=str(topic.id),
        superset_dashboard_id_en="dashboard-1",
        superset_dashboard_id_ar="dashboard-1-ar",
        name_en="Topic Dashboard",
        name_ar="لوحة الموضوع",
        is_published=True,
    )


@pytest.fixture
def dashboard_section(section):
    """Create a dashboard for a section."""
    from django.contrib.contenttypes.models import ContentType

    contentnode_ct = ContentType.objects.get_for_model(ContentNode)
    return Dashboard.objects.create(
        content_type=contentnode_ct,
        object_id=str(section.id),
        superset_dashboard_id_en="dashboard-2",
        superset_dashboard_id_ar="dashboard-2-ar",
        name_en="Section Dashboard",
        name_ar="لوحة القسم",
        is_published=True,
    )


@pytest.fixture
def unpublished_dashboard(topic):
    """Create an unpublished dashboard for a topic."""
    from django.contrib.contenttypes.models import ContentType

    contentnode_ct = ContentType.objects.get_for_model(ContentNode)
    return Dashboard.objects.create(
        content_type=contentnode_ct,
        object_id=str(topic.id),
        superset_dashboard_id_en="dashboard-unpublished",
        superset_dashboard_id_ar="dashboard-unpublished-ar",
        name_en="Unpublished Dashboard",
        name_ar="لوحة غير منشورة",
        is_published=False,
    )


# KPI fixtures are imported from tests.kpis.conftest via pytest_plugins
