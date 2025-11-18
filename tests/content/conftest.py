"""Fixtures specific to content app tests."""

from io import BytesIO

import pytest
from django.core.files.uploadedfile import InMemoryUploadedFile

from content.models import ContentNode, SectionMetadata, TopicMetadata


def create_test_image(filename: str = "test.png") -> InMemoryUploadedFile:
    """Create a valid test image file using Pillow."""
    from PIL import Image

    # Create a small valid PNG image
    img = Image.new("RGB", (10, 10), color="red")
    file_obj = BytesIO()
    img.save(file_obj, format="PNG")
    file_obj.seek(0)

    return InMemoryUploadedFile(
        file=file_obj,
        field_name="test",
        name=filename,
        content_type="image/png",
        size=len(file_obj.getvalue()),
        charset=None,
    )


def create_test_pdf(
    filename: str = "test.pdf", size_mb: float = 1
) -> InMemoryUploadedFile:
    """Create a simple test PDF file."""
    # PDF magic bytes: %PDF-
    pdf_content = b"%PDF-1.4\n" + b"\x00" * int(size_mb * 1024 * 1024)
    file_obj = BytesIO(pdf_content)
    return InMemoryUploadedFile(
        file=file_obj,
        field_name="test",
        name=filename,
        content_type="application/pdf",
        size=len(pdf_content),
        charset=None,
    )


def create_test_csv(filename: str = "test.csv") -> InMemoryUploadedFile:
    """Create a simple test CSV file."""
    csv_content = b"name,value\ntest1,100\ntest2,200"
    file_obj = BytesIO(csv_content)
    return InMemoryUploadedFile(
        file=file_obj,
        field_name="test",
        name=filename,
        content_type="text/csv",
        size=len(csv_content),
        charset=None,
    )


@pytest.fixture
def topic_data():
    """Return valid data for creating a topic."""
    return {
        "name_en": "Test Topic",
        "name_ar": "موضوع الاختبار",
        "description_en": "Test topic description",
        "description_ar": "وصف موضوع الاختبار",
        "metadata": {"key": "value"},
    }


@pytest.fixture
def section_data():
    """Return valid data for creating a section."""
    return {
        "name_en": "Test Section",
        "name_ar": "قسم الاختبار",
        "description_en": "Test section description",
        "description_ar": "وصف قسم الاختبار",
        "metadata": {"key": "value"},
    }


@pytest.fixture
def folder_data():
    """Return valid data for creating a folder."""
    return {
        "name_en": "Test Folder",
        "name_ar": "مجلد الاختبار",
        "description_en": "Test folder description",
        "description_ar": "وصف مجلد الاختبار",
        "metadata": {"key": "value"},
    }


@pytest.fixture
def topic():
    """Create and return a topic instance."""
    return ContentNode.objects.create(
        name_en="Sample Topic",
        name_ar="موضوع عينة",
        description_en="Sample topic description",
        description_ar="وصف الموضوع العينة",
        type="topic",
        parent=None,
        metadata={},
    )


@pytest.fixture
def section(topic):
    """Create and return a section instance under a topic."""
    return ContentNode.objects.create(
        name_en="Sample Section",
        name_ar="قسم عينة",
        description_en="Sample section description",
        description_ar="وصف القسم العينة",
        type="section",
        parent=topic,
        metadata={},
    )


@pytest.fixture
def folder(section):
    """Create and return a folder instance under a section."""
    return ContentNode.objects.create(
        name_en="Sample Folder",
        name_ar="مجلد عينة",
        description_en="Sample folder description",
        description_ar="وصف المجلد العينة",
        type="folder",
        parent=section,
        metadata={},
    )


@pytest.fixture
def multiple_topics():
    """Create and return multiple topic instances."""
    topics = []
    for i in range(3):
        topic = ContentNode.objects.create(
            name_en=f"Topic {i + 1}",
            name_ar=f"موضوع {i + 1}",
            description_en=f"Description for topic {i + 1}",
            description_ar=f"وصف الموضوع {i + 1}",
            type="topic",
            parent=None,
            metadata={},
        )
        topics.append(topic)
    return topics


@pytest.fixture
def topic_with_sections(topic):
    """Create a topic with multiple sections."""
    sections = []
    for i in range(2):
        section = ContentNode.objects.create(
            name_en=f"Section {i + 1}",
            name_ar=f"قسم {i + 1}",
            description_en=f"Section description {i + 1}",
            description_ar=f"وصف القسم {i + 1}",
            type="section",
            parent=topic,
            metadata={},
        )
        sections.append(section)
    return {"topic": topic, "sections": sections}


@pytest.fixture
def topic_metadata(topic):
    """Create and return topic metadata instance."""
    return TopicMetadata.objects.create(
        node=topic,
        icon="home",
        logo=create_test_image("logo.png"),
        banner=create_test_image("banner.png"),
    )


@pytest.fixture
def section_metadata(section):
    """Create and return section metadata instance."""
    return SectionMetadata.objects.create(
        node=section,
    )
