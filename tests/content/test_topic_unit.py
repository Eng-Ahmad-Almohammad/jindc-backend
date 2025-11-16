"""Unit tests for Topic endpoint (isolated component testing)."""

from io import BytesIO

import pytest
from django.core.files.uploadedfile import InMemoryUploadedFile
from rest_framework import serializers as drf_serializers

from content.models import ContentNode
from content.serializers import (
    ContentNodeCreateSerializer,
    ContentNodeDetailSerializer,
    ContentNodeListSerializer,
    TopicMetadataSerializer,
)


@pytest.mark.django_db
class TestTopicModel:
    """Unit tests for Topic model behavior."""

    def test_create_topic_with_valid_data(self, topic_data):
        """Test creating a topic with valid data."""
        # Type is not in topic_data anymore (set by view/endpoint)
        topic = ContentNode.objects.create(type="topic", parent=None, **topic_data)

        assert topic.id is not None
        assert topic.name_en == topic_data["name_en"]
        assert topic.name_ar == topic_data["name_ar"]
        assert topic.type == "topic"
        assert topic.parent is None
        assert topic.created_at is not None
        assert topic.updated_at is not None

    def test_topic_string_representation(self, topic):
        """Test topic __str__ method."""
        expected = f"Topic - {topic.name_en}"
        assert str(topic) == expected

    def test_topic_cannot_have_parent(self, topic_data, topic):
        """Test that a topic cannot have a parent (business rule)."""
        # This should be validated at serializer level, not model
        # Model allows it but serializer prevents it
        child_topic = ContentNode.objects.create(
            type="topic",
            parent=topic,  # Model doesn't prevent this
            **topic_data,
        )
        # Model creation succeeds, but serializer validation should fail
        assert child_topic.parent == topic

    def test_topic_children_relationship(self, topic, section):
        """Test topic can access its children."""
        assert section in topic.children.all()
        assert topic.children.count() == 1

    def test_topic_metadata_field(self, topic):
        """Test topic metadata JSON field."""
        topic.metadata = {"custom_key": "custom_value", "priority": 1}
        topic.save()

        refreshed_topic = ContentNode.objects.get(id=topic.id)
        assert refreshed_topic.metadata["custom_key"] == "custom_value"
        assert refreshed_topic.metadata["priority"] == 1


@pytest.mark.django_db
class TestTopicSerializer:
    """Unit tests for Topic serializers."""

    def test_create_serializer_with_valid_data(self, topic_data):
        """Test ContentNodeCreateSerializer with valid topic data."""
        # Type is inferred from context (set by view)
        serializer = ContentNodeCreateSerializer(
            data=topic_data,
            context={"node_type": "topic"},
        )
        assert serializer.is_valid(), serializer.errors
        topic = serializer.save(type="topic", parent=None)

        assert topic.name_en == topic_data["name_en"]
        assert topic.name_ar == topic_data["name_ar"]
        assert topic.type == "topic"

    def test_create_serializer_topic_with_parent_fails(self, topic_data, topic):
        """Test that creating a topic with a parent fails validation."""
        topic_data["parent"] = topic.id
        serializer = ContentNodeCreateSerializer(
            data=topic_data,
            context={"node_type": "topic"},
        )

        assert not serializer.is_valid()
        assert "parent" in serializer.errors
        assert "Topics cannot have a parent" in str(serializer.errors["parent"])

    def test_create_serializer_missing_required_fields(self):
        """Test serializer validation with missing required fields."""
        serializer = ContentNodeCreateSerializer(
            data={},
            context={"node_type": "topic"},
        )

        assert not serializer.is_valid()
        assert "name_en" in serializer.errors
        assert "name_ar" in serializer.errors
        # type is read-only and comes from context, not validated as required

    def test_create_serializer_duplicate_name_en(self, topic, topic_data):
        """Test creating topic with duplicate English name fails."""
        topic_data["name_en"] = topic.name_en  # Same English name
        topic_data["name_ar"] = "different arabic name"
        serializer = ContentNodeCreateSerializer(
            data=topic_data,
            context={"node_type": "topic"},
        )

        assert not serializer.is_valid()
        assert "name_en" in serializer.errors

    def test_create_serializer_duplicate_name_ar(self, topic, topic_data):
        """Test creating topic with duplicate Arabic name fails."""
        topic_data["name_en"] = "Different English Name"
        topic_data["name_ar"] = topic.name_ar  # Same Arabic name
        serializer = ContentNodeCreateSerializer(
            data=topic_data,
            context={"node_type": "topic"},
        )

        assert not serializer.is_valid()
        assert "name_ar" in serializer.errors

    def test_list_serializer_fields(self, topic):
        """Test ContentNodeListSerializer includes correct fields."""
        serializer = ContentNodeListSerializer(topic)
        data = serializer.data

        assert "id" in data
        assert "name_en" in data
        assert "name_ar" in data
        assert "type" in data
        assert "children_count" in data
        assert "kpi_count" in data
        assert "has_metadata" in data
        assert "created_at" in data
        assert "updated_at" in data

    def test_list_serializer_children_count(self, topic_with_sections):
        """Test children_count method in ListSerializer."""
        topic = topic_with_sections["topic"]
        serializer = ContentNodeListSerializer(topic)

        assert serializer.data["children_count"] == 2

    def test_list_serializer_has_metadata_false(self, topic):
        """Test has_metadata returns False when no metadata."""
        serializer = ContentNodeListSerializer(topic)
        assert serializer.data["has_metadata"] is False

    def test_list_serializer_has_metadata_true(self, topic_metadata):
        """Test has_metadata returns True when metadata exists."""
        topic = topic_metadata.node
        serializer = ContentNodeListSerializer(topic)
        assert serializer.data["has_metadata"] is True

    def test_serializer_allows_missing_node_type_context(self):
        """Serializer validation succeeds even when node_type not supplied."""
        serializer = ContentNodeCreateSerializer(
            data={"name_en": "Loose Node", "name_ar": "عقدة"},
        )
        assert serializer.is_valid(), serializer.errors
        assert serializer.validated_data["name_en"] == "Loose Node"

    def test_validate_hierarchy_skips_when_node_type_missing(self):
        """Hierarchy validation no-ops when node_type not provided."""
        serializer = ContentNodeCreateSerializer(
            data={"name_en": "No Type", "name_ar": "بدون نوع"},
        )
        # Should not raise since node_type is None
        assert serializer.is_valid(), serializer.errors
        assert "parent" not in serializer.validated_data

    def test_detail_serializer_fields(self, topic):
        """Test ContentNodeDetailSerializer includes correct fields."""
        serializer = ContentNodeDetailSerializer(topic)
        data = serializer.data

        assert "id" in data
        assert "metadata" in data
        assert "children_count" in data
        assert "kpi_count" in data
        assert "folder_count" in data
        assert "dataset_count" in data

    def test_update_serializer_type_is_read_only(self, topic, topic_data):
        """Test that type field is read-only and cannot be changed."""
        topic_data["type"] = "section"  # Try to change type (will be ignored)
        serializer = ContentNodeCreateSerializer(
            topic,
            data=topic_data,
            partial=False,
            context={"node_type": "topic"},
        )

        # Validation passes because type is read-only and ignored
        assert serializer.is_valid(), serializer.errors
        updated_topic = serializer.save()
        # Type remains unchanged
        assert updated_topic.type == "topic"

    def test_partial_update_without_changing_type(self, topic):
        """Test partial update without changing type succeeds."""
        update_data = {"name_en": "Updated Topic Name"}
        serializer = ContentNodeCreateSerializer(
            topic,
            data=update_data,
            partial=True,
        )

        assert serializer.is_valid(), serializer.errors
        updated_topic = serializer.save()
        assert updated_topic.name_en == "Updated Topic Name"
        assert updated_topic.type == "topic"  # Type unchanged


@pytest.mark.django_db
class TestTopicValidation:
    """Unit tests for Topic validation rules."""

    def test_validate_topic_without_parent(self):
        """Test _validate_topic method accepts None parent."""
        serializer = ContentNodeCreateSerializer()
        # Should not raise exception
        serializer._validate_topic(None)

    def test_validate_topic_with_parent_raises_error(self, topic):
        """Test _validate_topic method rejects parent."""
        serializer = ContentNodeCreateSerializer()
        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer._validate_topic(topic)

        assert "parent" in exc_info.value.detail
        assert "cannot have a parent" in str(exc_info.value.detail["parent"]).lower()

    def test_validate_name_uniqueness_same_type(self, topic):
        """Test _validate_name_uniqueness rejects duplicate names in same type."""
        serializer = ContentNodeCreateSerializer()

        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer._validate_name_uniqueness(
                "topic",
                topic.name_en,
                "Different Arabic",
            )
        assert "name_en" in exc_info.value.detail

    def test_validate_name_uniqueness_different_type(self, topic):
        """Test name uniqueness allows same name for different types."""
        serializer = ContentNodeCreateSerializer()

        # Should not raise exception - different type
        try:
            serializer._validate_name_uniqueness(
                "section",  # Different type
                topic.name_en,
                topic.name_ar,
            )
        except drf_serializers.ValidationError:
            pytest.fail("Should allow same name for different types")

    def test_type_immutability_on_update(self, topic):
        """Test that type cannot be changed when updating."""
        # When updating, the instance type should remain unchanged
        # Even if different type is in context, validate should detect mismatch
        serializer = ContentNodeCreateSerializer(
            instance=topic,
            data={"name_en": "Updated Name"},
            partial=True,
            context={"node_type": "topic"},  # Correct type
        )

        # This should work fine
        assert serializer.is_valid(), serializer.errors

        # Now try with mismatched type in context
        serializer2 = ContentNodeCreateSerializer(
            instance=topic,
            data={"name_en": "Updated Name"},
            partial=True,
            context={"node_type": "section"},  # Wrong type!
        )

        # This should fail validation
        assert not serializer2.is_valid()
        assert "type" in serializer2.errors


@pytest.mark.django_db
class TestTopicMetadataValidation:
    """Unit tests for TopicMetadata validation."""

    def create_mock_file(
        self,
        filename: str,
        content: bytes,
        content_type: str,
        size: int | None = None,
    ) -> InMemoryUploadedFile:
        """Helper to create mock uploaded file."""
        file_obj = BytesIO(content)
        if size is None:
            size = len(content)
        return InMemoryUploadedFile(
            file=file_obj,
            field_name="test",
            name=filename,
            content_type=content_type,
            size=size,
            charset=None,
        )

    def test_validate_icon_valid_name(self, topic):
        """Test icon validation accepts valid Lucide icon name."""
        serializer = TopicMetadataSerializer(context={"node": topic})
        validated = serializer.validate_icon("home")
        assert validated == "home"

    def test_validate_icon_valid_name_with_hyphen(self, topic):
        """Test icon validation accepts valid icon name with hyphen."""
        serializer = TopicMetadataSerializer(context={"node": topic})
        validated = serializer.validate_icon("file-text")
        assert validated == "file-text"

    def test_validate_icon_valid_name_with_underscore(self, topic):
        """Test icon validation accepts valid icon name with underscore."""
        serializer = TopicMetadataSerializer(context={"node": topic})
        validated = serializer.validate_icon("arrow_right")
        assert validated == "arrow_right"

    def test_validate_icon_empty_string(self, topic):
        """Test icon validation rejects empty string."""
        serializer = TopicMetadataSerializer(context={"node": topic})
        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer.validate_icon("")

        error_message = str(exc_info.value.detail[0])
        assert "required" in error_message.lower()

    def test_validate_icon_invalid_characters(self, topic):
        """Test icon validation rejects invalid characters."""
        serializer = TopicMetadataSerializer(context={"node": topic})
        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer.validate_icon("invalid icon!")

        error_message = str(exc_info.value.detail[0])
        assert (
            "lowercase letters" in error_message.lower()
            or "hyphens" in error_message.lower()
        )

    def test_validate_icon_too_long(self, topic):
        """Test icon validation rejects names exceeding length limit."""
        long_name = "a" * 101  # 101 characters
        serializer = TopicMetadataSerializer(context={"node": topic})
        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer.validate_icon(long_name)

        error_message = str(exc_info.value.detail[0])
        assert "100" in error_message or "characters" in error_message.lower()

    def test_validate_icon_strips_whitespace(self, topic):
        """Test icon validation strips whitespace."""
        serializer = TopicMetadataSerializer(context={"node": topic})
        validated = serializer.validate_icon("  home  ")
        assert validated == "home"

    def test_validate_quality_standards_file_valid_pdf(self, topic):
        """Test quality standards file validation accepts valid PDF."""
        # PDF magic bytes
        pdf_content = b"%PDF-1.4" + b"\x00" * 100
        pdf_file = self.create_mock_file(
            "standards.pdf",
            pdf_content,
            "application/pdf",
        )

        serializer = TopicMetadataSerializer(context={"node": topic})
        validated = serializer.validate_quality_standards_file(pdf_file)
        assert validated == pdf_file

    def test_validate_quality_standards_file_invalid_type(self, topic):
        """Test quality standards file validation rejects non-PDF."""
        # DOCX is not allowed
        docx_content = b"PK\x03\x04" + b"\x00" * 100
        docx_file = self.create_mock_file(
            "standards.docx",
            docx_content,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )

        serializer = TopicMetadataSerializer(context={"node": topic})
        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer.validate_quality_standards_file(docx_file)

        error_message = str(exc_info.value.detail[0])
        assert "Invalid file type" in error_message or "PDF" in error_message

    def test_validate_quality_standards_file_size_limit_50mb(self, topic):
        """Test quality standards file accepts files up to 50MB."""
        pdf_content = b"%PDF-1.4" + b"\x00" * 100
        # 45MB file (should be valid)
        pdf_file = self.create_mock_file(
            "standards.pdf",
            pdf_content,
            "application/pdf",
            size=45 * 1024 * 1024,
        )

        serializer = TopicMetadataSerializer(context={"node": topic})
        validated = serializer.validate_quality_standards_file(pdf_file)
        assert validated == pdf_file

    def test_validate_topic_metadata_requires_topic_node(self, section):
        """Validate method should reject non-topic nodes."""
        serializer = TopicMetadataSerializer(context={"node": section})
        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer.validate({})

        assert "node" in exc_info.value.detail
        assert "topic" in str(exc_info.value.detail["node"]).lower()

    def test_validate_topic_metadata_prevents_duplicates(self, topic_metadata):
        """Validate method should prevent duplicate metadata for a topic."""
        topic = topic_metadata.node
        serializer = TopicMetadataSerializer(context={"node": topic})

        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer.validate({})

        assert "node" in exc_info.value.detail
        assert "already exists" in str(exc_info.value.detail["node"]).lower()

    def test_validate_quality_standards_file_exceeds_50mb(self, topic):
        """Test quality standards file rejects files larger than 50MB."""
        pdf_content = b"%PDF-1.4" + b"\x00" * 100
        # 51MB file (should be invalid)
        pdf_file = self.create_mock_file(
            "large_standards.pdf",
            pdf_content,
            "application/pdf",
            size=51 * 1024 * 1024,
        )
        serializer = TopicMetadataSerializer(context={"node": topic})
        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer.validate_quality_standards_file(pdf_file)
        error_message = str(exc_info.value.detail[0])
        assert "50" in error_message or "size" in error_message.lower()

    def test_validate_logo_and_banner_accept_valid_images(self, topic):
        """Test logo and banner validation accept valid image files."""
        serializer = TopicMetadataSerializer(context={"node": topic})
        logo = self.create_mock_file("logo.png", b"image-content", "image/png")
        validated_logo = serializer.validate_logo(logo)
        assert validated_logo == logo

        banner = self.create_mock_file("banner.png", b"image-content", "image/png")
        validated_banner = serializer.validate_banner(banner)
        assert validated_banner == banner

    def test_validate_logo_invalid_type(self, topic):
        """Logo validation rejects unsupported file types."""
        serializer = TopicMetadataSerializer(context={"node": topic})
        invalid_logo = InMemoryUploadedFile(
            file=BytesIO(b"not-an-image"),
            field_name="logo",
            name="logo.txt",
            content_type="text/plain",
            size=11,
            charset=None,
        )
        with pytest.raises(drf_serializers.ValidationError):
            serializer.validate_logo(invalid_logo)

    def test_validate_banner_invalid_type(self, topic):
        """Banner validation rejects unsupported file types."""
        serializer = TopicMetadataSerializer(context={"node": topic})
        invalid_banner = InMemoryUploadedFile(
            file=BytesIO(b"not-an-image"),
            field_name="banner",
            name="banner.txt",
            content_type="text/plain",
            size=11,
            charset=None,
        )
        with pytest.raises(drf_serializers.ValidationError):
            serializer.validate_banner(invalid_banner)

    def test_validate_quality_standards_file_none(self, topic):
        """Quality standards file validation returns None when not provided."""
        serializer = TopicMetadataSerializer(context={"node": topic})
        assert serializer.validate_quality_standards_file(None) is None

    def test_topic_metadata_validate_requires_node(self):
        """Serializer validate returns attrs when node missing."""
        serializer = TopicMetadataSerializer()
        assert serializer.validate({}) == {}

    def test_topic_metadata_validate_rejects_non_topic_node(self, section):
        """Serializer validate raises error when node is not topic."""
        serializer = TopicMetadataSerializer(context={"node": section})
        with pytest.raises(drf_serializers.ValidationError) as exc_info:
            serializer.validate({})
        assert "node" in exc_info.value.detail

    def test_topic_metadata_str(self, topic_metadata):
        """Test TopicMetadata __str__ returns friendly name."""
        assert str(topic_metadata) == f"Metadata for {topic_metadata.node.name_en}"


@pytest.mark.django_db
class TestTopicQuerySet:
    """Unit tests for Topic model queryset operations."""

    def test_filter_topics_only(self, topic, section, folder):
        """Test filtering only topics from mixed content nodes."""
        topics = ContentNode.objects.filter(type="topic")

        assert topic in topics
        assert section not in topics
        assert folder not in topics

    def test_topic_count(self, multiple_topics):
        """Test counting topics."""
        count = ContentNode.objects.filter(type="topic").count()
        assert count == 3

    def test_topic_ordering_by_created_at(self, multiple_topics):
        """Test ordering topics by creation date."""
        topics = ContentNode.objects.filter(type="topic").order_by("-created_at")

        # Most recent first
        assert list(topics) == list(reversed(multiple_topics))

    def test_select_related_optimization(self, topic, django_assert_num_queries):
        """Test select_related for parent relationship."""
        # This test verifies the query optimization pattern used in views
        topics = ContentNode.objects.filter(type="topic").select_related("parent")

        # Force evaluation of queryset
        topic_list = list(topics)

        with django_assert_num_queries(0):
            # Access parent (already loaded via select_related)
            _ = topic_list[0].parent

    def test_prefetch_children(self, topic_with_sections, django_assert_num_queries):
        """Test prefetching children relationship."""
        topics = ContentNode.objects.filter(type="topic").prefetch_related("children")

        # Force evaluation of queryset
        topic_list = list(topics)

        with django_assert_num_queries(0):
            # Access children (already loaded via prefetch_related)
            children_list = list(topic_list[0].children.all())
            assert len(children_list) == 2
