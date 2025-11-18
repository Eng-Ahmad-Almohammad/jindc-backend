"""Test upload utils unit."""

import uuid
from types import SimpleNamespace
from unittest import mock

import pytest

from utils.upload import (
    generate_unique_filename,
    sanitize_filename,
    section_metadata_upload_path,
    topic_banner_upload_path,
    topic_icon_upload_path,
    topic_logo_upload_path,
    topic_quality_standards_upload_path,
)


def test_sanitize_filename_truncates_and_cleans():
    """sanitize_filename should clean characters and enforce max length."""
    long_name = "Inv@lid File-Name ()" + "x" * 150 + ".pdf"

    sanitized = sanitize_filename(long_name)

    assert " " not in sanitized
    assert "-" not in sanitized
    assert len(sanitized) == 100


@mock.patch("utils.upload.uuid.uuid4")
def test_generate_unique_filename_uses_uuid(mock_uuid):
    """generate_unique_filename should embed sanitized name and UUID."""
    mock_uuid.return_value = uuid.UUID("11111111-2222-3333-4444-555555555555")

    result = generate_unique_filename(SimpleNamespace(), "My File.pdf", "topics/test")

    assert result.startswith(
        "topics/test/My_File--11111111-2222-3333-4444-555555555555",
    )
    assert result.endswith(".pdf")
    mock_uuid.assert_called_once_with()


@pytest.mark.parametrize(
    ("function", "base_path"),
    [
        (topic_quality_standards_upload_path, "topics/quality_standards"),
        (topic_icon_upload_path, "topics/icons"),
        (topic_logo_upload_path, "topics/logos"),
        (topic_banner_upload_path, "topics/banners"),
        (section_metadata_upload_path, "sections/metadata"),
    ],
)
@mock.patch("utils.upload.generate_unique_filename", return_value="sentinel/path")
def test_upload_path_helpers_delegate_to_generate(mock_generate, function, base_path):
    """Upload helper functions should call generate_unique_filename with expected base path."""
    result = function(SimpleNamespace(), "file.pdf")

    assert result == "sentinel/path"
    mock_generate.assert_called_once_with(mock.ANY, "file.pdf", base_path)
    mock_generate.reset_mock()
