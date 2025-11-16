"""Unit tests for Folder model and validation."""

import pytest

from content.models import ContentNode
from content.serializers import ContentNodeCreateSerializer


@pytest.mark.django_db
class TestFolderModel:
    """Test ContentNode model behavior for folders."""

    def test_folder_requires_parent(self, section):
        """Test that folders must have a parent section."""
        folder = ContentNode.objects.create(
            name_en="Folder with Parent",
            name_ar="مجلد مع القسم الأصلي",
            description_en="Folder description",
            description_ar="وصف المجلد",
            type="folder",
            parent=section,
        )

        assert folder.parent == section
        assert folder.type == "folder"

    def test_folder_parent_must_be_section(self, folder):
        """Test folder parent validation - parent must be section."""
        # This is enforced at serializer level
        assert folder.parent.type == "section"

    def test_folder_str_representation(self, folder):
        """Test string representation of folder."""
        assert str(folder) == "Folder - Sample Folder"
        assert folder.name_en in str(folder)

    def test_folder_ordering(self, section):
        """Test folders are ordered by created_at."""
        ContentNode.objects.create(
            name_en="First Folder",
            name_ar="المجلد الأول",
            type="folder",
            parent=section,
        )
        ContentNode.objects.create(
            name_en="Second Folder",
            name_ar="المجلد الثاني",
            type="folder",
            parent=section,
        )

        folders = list(ContentNode.objects.filter(type="folder").order_by("created_at"))
        assert len(folders) == 2
        assert folders[0].name_en == "First Folder"
        assert folders[1].name_en == "Second Folder"

    def test_folder_has_no_children(self, folder):
        """Test that folders are leaf nodes (no children)."""
        # Folders should not have children in the hierarchy
        assert folder.children.count() == 0


@pytest.mark.django_db
class TestFolderValidation:
    """Test folder validation rules."""

    def test_folder_requires_parent_validation(self, folder_data):
        """Test that folder validation with explicitly null parent fails."""
        folder_data["parent"] = None
        serializer = ContentNodeCreateSerializer(
            data=folder_data,
            context={"node_type": "folder"},
        )

        # Should fail because folder needs parent
        assert not serializer.is_valid()
        assert "parent" in serializer.errors

    def test_folder_with_valid_parent(self, section, folder_data):
        """Test folder validation passes with section parent."""
        folder_data["parent"] = str(section.id)
        serializer = ContentNodeCreateSerializer(
            data=folder_data,
            context={"node_type": "folder"},
        )

        assert serializer.is_valid(), serializer.errors
        assert serializer.validated_data["parent"] == section

    def test_folder_name_uniqueness(self, section, folder_data):
        """Test folder name must be unique within folders."""
        # Create first folder
        ContentNode.objects.create(
            name_en="Unique Folder",
            name_ar="مجلد فريد",
            type="folder",
            parent=section,
        )

        # Try to create another folder with same English name
        folder_data["name_en"] = "Unique Folder"
        folder_data["name_ar"] = "مجلد مختلف"
        serializer = ContentNodeCreateSerializer(
            data=folder_data,
            context={"node_type": "folder"},
        )

        assert not serializer.is_valid()
        assert "name_en" in serializer.errors

    def test_folder_can_share_name_with_section(self, section, folder_data):
        """Test folder can have same name as section (different types)."""
        folder_data["name_en"] = section.name_en
        folder_data["name_ar"] = "مجلد مختلف"
        folder_data["parent"] = str(section.id)

        serializer = ContentNodeCreateSerializer(
            data=folder_data,
            context={"node_type": "folder"},
        )

        assert serializer.is_valid(), serializer.errors

    def test_folder_type_immutability(self, folder):
        """Test that folder type cannot be changed to another type."""
        serializer = ContentNodeCreateSerializer(
            instance=folder,
            data={"name_en": "Updated Name"},
            partial=True,
            context={"node_type": "section"},  # Wrong type!
        )

        assert not serializer.is_valid()
        assert "type" in serializer.errors


@pytest.mark.django_db
class TestFolderSerializer:
    """Test ContentNodeCreateSerializer for folders."""

    def test_folder_serializer_valid_data(self, section, folder_data):
        """Test folder serializer with valid data."""
        folder_data["parent"] = str(section.id)
        serializer = ContentNodeCreateSerializer(
            data=folder_data,
            context={"node_type": "folder"},
        )

        assert serializer.is_valid(), serializer.errors
        folder = serializer.save(type="folder", parent=section)

        assert folder.type == "folder"
        assert folder.parent == section
        assert folder.name_en == folder_data["name_en"]

    def test_folder_serializer_missing_required_fields(self):
        """Test folder serializer with missing required fields."""
        serializer = ContentNodeCreateSerializer(
            data={},
            context={"node_type": "folder"},
        )

        assert not serializer.is_valid()
        assert "name_en" in serializer.errors
        assert "name_ar" in serializer.errors

    def test_folder_serializer_rejects_non_section_parent(self, topic, folder_data):
        """Folder serializer rejects parent that is not a section."""
        folder_data["parent"] = str(topic.id)
        serializer = ContentNodeCreateSerializer(
            data=folder_data,
            context={"node_type": "folder"},
        )

        assert not serializer.is_valid()
        assert "parent" in serializer.errors

    def test_folder_update_preserves_type(self, folder):
        """Test updating folder preserves its type."""
        serializer = ContentNodeCreateSerializer(
            instance=folder,
            data={"name_en": "Updated Folder Name"},
            partial=True,
            context={"node_type": "folder"},
        )

        assert serializer.is_valid(), serializer.errors
        updated_folder = serializer.save()

        assert updated_folder.type == "folder"
        assert updated_folder.name_en == "Updated Folder Name"

    def test_folder_metadata_field_optional(self, section, folder_data):
        """Test folder metadata field is optional."""
        folder_data.pop("metadata")
        folder_data["parent"] = str(section.id)

        serializer = ContentNodeCreateSerializer(
            data=folder_data,
            context={"node_type": "folder"},
        )

        assert serializer.is_valid(), serializer.errors
        folder = serializer.save(type="folder", parent=section)
        assert folder.metadata == {}
