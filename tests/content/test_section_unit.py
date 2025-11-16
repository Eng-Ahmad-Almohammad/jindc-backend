"""Unit tests for Section model and validation."""

from io import BytesIO

import pytest
from django.core.files.uploadedfile import InMemoryUploadedFile
from rest_framework import serializers as drf_serializers

from content.models import ContentNode
from content.serializers import ContentNodeCreateSerializer, SectionMetadataSerializer
from tests.content.conftest import create_test_csv, create_test_pdf


@pytest.mark.django_db
class TestSectionModel:
    """Test ContentNode model behavior for sections."""

    def test_section_requires_parent(self, topic):
        """Test that sections must have a parent topic."""
        section = ContentNode.objects.create(
            name_en="Section with Parent",
            name_ar="قسم مع الموضوع الأصلي",
            description_en="Section description",
            description_ar="وصف القسم",
            type="section",
            parent=topic,
        )

        assert section.parent == topic
        assert section.type == "section"

    def test_section_parent_must_be_topic(self, section, folder):
        """Test section parent validation - parent cannot be a folder."""
        # This is enforced at serializer level
        # Model allows it, but API should prevent it
        assert section.parent.type == "topic"

    def test_section_relationships(self, section, folder):
        """Test section can have folders as children."""
        assert folder.parent == section
        assert folder in section.children.all()

    def test_section_str_representation(self, section):
        """Test string representation of section."""
        assert str(section) == "Section - Sample Section"
        assert section.name_en in str(section)

    def test_section_ordering(self, topic):
        """Test sections are ordered by created_at."""
        ContentNode.objects.create(
            name_en="First Section",
            name_ar="القسم الأول",
            type="section",
            parent=topic,
        )
        ContentNode.objects.create(
            name_en="Second Section",
            name_ar="القسم الثاني",
            type="section",
            parent=topic,
        )

        sections = list(
            ContentNode.objects.filter(type="section").order_by("created_at"),
        )
        assert len(sections) == 2
        assert sections[0].name_en == "First Section"
        assert sections[1].name_en == "Second Section"


@pytest.mark.django_db
class TestSectionValidation:
    """Test section validation rules."""

    def test_section_requires_parent_validation(self, section_data):
        """Test that section validation with explicitly null parent fails."""
        section_data["parent"] = None
        serializer = ContentNodeCreateSerializer(
            data=section_data,
            context={"node_type": "section"},
        )

        # Should fail because section needs parent
        assert not serializer.is_valid()
        assert "parent" in serializer.errors

    def test_section_with_valid_parent(self, topic, section_data):
        """Test section validation passes with topic parent."""
        section_data["parent"] = str(topic.id)
        serializer = ContentNodeCreateSerializer(
            data=section_data,
            context={"node_type": "section"},
        )

        assert serializer.is_valid(), serializer.errors
        assert serializer.validated_data["parent"] == topic

    def test_section_name_uniqueness(self, topic, section_data):
        """Test section name must be unique within sections."""
        # Create first section
        ContentNode.objects.create(
            name_en="Unique Section",
            name_ar="قسم فريد",
            type="section",
            parent=topic,
        )

        # Try to create another section with same English name
        section_data["name_en"] = "Unique Section"
        section_data["name_ar"] = "قسم مختلف"
        serializer = ContentNodeCreateSerializer(
            data=section_data,
            context={"node_type": "section"},
        )

        assert not serializer.is_valid()
        assert "name_en" in serializer.errors

    def test_section_can_share_name_with_topic(self, topic, section_data):
        """Test section can have same name as topic (different types)."""
        section_data["name_en"] = topic.name_en
        section_data["name_ar"] = "قسم مختلف"
        section_data["parent"] = str(topic.id)

        serializer = ContentNodeCreateSerializer(
            data=section_data,
            context={"node_type": "section"},
        )

        assert serializer.is_valid(), serializer.errors

    def test_section_type_immutability(self, section):
        """Test that section type cannot be changed to another type."""
        serializer = ContentNodeCreateSerializer(
            instance=section,
            data={"name_en": "Updated Name"},
            partial=True,
            context={"node_type": "topic"},  # Wrong type!
        )

        assert not serializer.is_valid()
        assert "type" in serializer.errors


@pytest.mark.django_db
class TestSectionSerializer:
    """Test ContentNodeCreateSerializer for sections."""

    def test_section_serializer_valid_data(self, topic, section_data):
        """Test section serializer with valid data."""
        section_data["parent"] = str(topic.id)
        serializer = ContentNodeCreateSerializer(
            data=section_data,
            context={"node_type": "section"},
        )

        assert serializer.is_valid(), serializer.errors
        section = serializer.save(type="section", parent=topic)

        assert section.type == "section"
        assert section.parent == topic
        assert section.name_en == section_data["name_en"]

    def test_section_serializer_missing_required_fields(self):
        """Test section serializer with missing required fields."""
        serializer = ContentNodeCreateSerializer(
            data={},
            context={"node_type": "section"},
        )

        assert not serializer.is_valid()
        assert "name_en" in serializer.errors
        assert "name_ar" in serializer.errors

    def test_section_serializer_rejects_non_topic_parent(self, folder, section_data):
        """Section serializer rejects parent that is not a topic."""
        section_data["name_en"] = "Section With Invalid Parent"
        section_data["name_ar"] = "قسم مع والد غير صالح"
        section_data["parent"] = str(folder.id)

        serializer = ContentNodeCreateSerializer(
            data=section_data,
            context={"node_type": "section"},
        )

        assert not serializer.is_valid()
        assert "parent" in serializer.errors

    def test_section_update_preserves_type(self, section):
        """Test updating section preserves its type."""
        serializer = ContentNodeCreateSerializer(
            instance=section,
            data={"name_en": "Updated Section Name"},
            partial=True,
            context={"node_type": "section"},
        )

        assert serializer.is_valid(), serializer.errors
        updated_section = serializer.save()

        assert updated_section.type == "section"
        assert updated_section.name_en == "Updated Section Name"

    def test_section_metadata_field_optional(self, topic, section_data):
        """Test section metadata field is optional."""
        section_data.pop("metadata")
        section_data["parent"] = str(topic.id)

        serializer = ContentNodeCreateSerializer(
            data=section_data,
            context={"node_type": "section"},
        )

        assert serializer.is_valid(), serializer.errors
        section = serializer.save(type="section", parent=topic)
        assert section.metadata == {}


@pytest.mark.django_db
class TestSectionMetadataValidation:
    """Unit tests for SectionMetadata serializer validation."""

    def test_validate_metadata_file_accepts_supported_types(self, section):
        """Metadata file validation accepts allowed file types."""
        serializer = SectionMetadataSerializer(context={"node": section})
        csv_file = create_test_csv("metadata.csv")
        validated = serializer.validate_metadata_file(csv_file)
        assert validated == csv_file

    def test_validate_metadata_file_rejects_invalid_type(self, section):
        """Metadata file validation rejects unsupported file types."""
        serializer = SectionMetadataSerializer(context={"node": section})
        invalid_content = BytesIO(b"not-a-valid-file-type")
        invalid_file = InMemoryUploadedFile(
            file=invalid_content,
            field_name="metadata_file",
            name="metadata.txt",
            content_type="text/plain",
            size=len(invalid_content.getvalue()),
            charset=None,
        )

        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer.validate_metadata_file(invalid_file)

        error_message = str(exc_info.value.detail[0])
        assert "invalid" in error_message.lower() or "allowed" in error_message.lower()

    def test_validate_metadata_file_size_limit(self, section):
        """Metadata file validation enforces 50MB size limit."""
        serializer = SectionMetadataSerializer(context={"node": section})
        large_pdf = create_test_pdf("metadata.pdf", size_mb=51)
        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer.validate_metadata_file(large_pdf)

        error_message = str(exc_info.value.detail[0])
        assert "50" in error_message or "size" in error_message.lower()

    def test_validate_metadata_file_none_returns_value(self, section):
        """Metadata file validation returns None when value not provided."""
        serializer = SectionMetadataSerializer(context={"node": section})
        assert serializer.validate_metadata_file(None) is None

    def test_validate_requires_section_node(self, topic):
        """Serializer validate should reject non-section nodes."""
        serializer = SectionMetadataSerializer(context={"node": topic})
        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer.validate({})

        assert "node" in exc_info.value.detail
        assert "section" in str(exc_info.value.detail["node"]).lower()

    def test_validate_prevents_duplicate_metadata(self, section_metadata):
        """Serializer validate should prevent duplicate metadata."""
        section = section_metadata.node
        serializer = SectionMetadataSerializer(context={"node": section})

        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer.validate({})

        assert "node" in exc_info.value.detail
        assert "already exists" in str(exc_info.value.detail["node"]).lower()

    def test_section_metadata_validate_requires_node(self):
        """Serializer validate returns attrs when node missing."""
        serializer = SectionMetadataSerializer()
        assert serializer.validate({}) == {}

    def test_section_metadata_str(self, section_metadata):
        """Test SectionMetadata __str__ returns friendly name."""
        assert str(section_metadata) == f"Metadata for {section_metadata.node.name_en}"

    def test_section_metadata_validate_requires_section_node(self, topic):
        """Serializer validate raises error when node is not section."""
        serializer = SectionMetadataSerializer(context={"node": topic})
        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer.validate({})
        assert "node" in exc_info.value.detail

    def test_section_metadata_validate_allows_section(self, section):
        """Serializer validate returns attrs when node is section and no metadata."""
        serializer = SectionMetadataSerializer(context={"node": section})
        assert serializer.validate({}) == {}
