"""Unit tests for utils.file helpers."""

from types import SimpleNamespace
from unittest import mock

import pytest

from utils.exceptions import FileSizeExceededError, InvalidFileTypeError
from utils.file import (
    _build_allowed_mime_types,
    _has_consistent_delimiters,
    _is_csv_file,
    _is_xlsx_file,
    _validate_csv_content,
    _validate_file_type,
    validate_file_by_size_and_mime_type,
)


class FakeFile:
    """Simple in-memory file-like object for testing."""

    def __init__(
        self: "FakeFile",
        name: str,
        content: bytes,
        content_type: str | None = None,
        size: int | None = None,
    ):
        """Initialize the fake file."""
        self.name = name
        self._content = content
        self.content_type = content_type
        self.size = size if size is not None else len(content)
        self._pos = 0

    def read(self, n: int = -1) -> bytes:
        """Read the content."""
        if n < 0:
            chunk = self._content[self._pos :]
            self._pos = len(self._content)
            return chunk

        end = min(self._pos + n, len(self._content))
        chunk = self._content[self._pos : end]
        self._pos = end
        return chunk

    def seek(self, pos: int) -> None:
        """Seek to the position."""
        self._pos = pos


class BadContent:
    """Content object that raises during decode."""

    def decode(self, *args, **kwargs):
        """Decode the content."""
        raise UnicodeDecodeError("utf-8", b"", 0, 1, "invalid data")


class EmptyLinesString(str):
    """String subclass that simulates no lines after splitting."""

    def split(self, *args, **kwargs):  # pragma: no cover - simple override
        """Split the string into lines."""
        return []


@mock.patch("utils.file.filetype.guess")
def test_validate_file_by_size_and_mime_type_accepts_allowed_magic_bytes(mock_guess):
    """Files with allowed magic bytes should validate successfully."""
    mock_guess.return_value = SimpleNamespace(mime="application/pdf")
    fake = FakeFile("document.pdf", b"%PDF-1.4 test content", "application/pdf")

    validate_file_by_size_and_mime_type(fake, allowed_types=["PDF"])

    mock_guess.assert_called_once()


def test_validate_file_by_size_and_mime_type_defaults_to_empty_allowed_types():
    """Default allowed types should fall back to empty list and raise error."""
    fake = FakeFile("note.txt", b"plain text", content_type="text/plain")

    with pytest.raises(InvalidFileTypeError):
        validate_file_by_size_and_mime_type(fake)


def test_validate_file_by_size_and_mime_type_size_exceeded():
    """Files exceeding size limit should raise FileSizeExceededError."""
    fake = FakeFile(
        "big.pdf",
        b"%PDF-1.4 data",
        size=6 * 1024 * 1024,
        content_type="application/pdf",
    )

    with pytest.raises(FileSizeExceededError):
        validate_file_by_size_and_mime_type(fake, max_size_mb=5, allowed_types=["PDF"])


@mock.patch("utils.file.filetype.guess")
def test_validate_file_by_size_and_mime_type_invalid_type(mock_guess):
    """Files with disallowed type should raise InvalidFileTypeError."""
    mock_guess.return_value = None
    fake = FakeFile("note.txt", b"plain text content", content_type=None)

    with pytest.raises(InvalidFileTypeError):
        validate_file_by_size_and_mime_type(fake, allowed_types=["PDF"])


def test_build_allowed_mime_types_invalid():
    """_build_allowed_mime_types should raise ValueError for unknown types."""
    with pytest.raises(ValueError, match=r"^Invalid file types passed: UNKNOWN$"):
        _build_allowed_mime_types(["PDF", "UNKNOWN"])


def test_build_allowed_mime_types_success():
    """Friendly type names should be converted to MIME types (case-insensitive)."""
    assert _build_allowed_mime_types(["pdf", "Csv"]) == [
        "application/pdf",
        "text/csv",
    ]


def test_validate_file_type_csv_content_type():
    """CSV detection should succeed when content_type is csv."""
    result = _validate_file_type(
        kind=None,
        file_extension=".csv",
        content_type="text/csv",
        file_content=b"",
        allowed_mime_types=["text/csv"],
    )
    assert result is True


def test_validate_file_type_returns_false_when_no_match():
    """_validate_file_type should return False when detection fails."""
    result = _validate_file_type(
        kind=None,
        file_extension=".txt",
        content_type=None,
        file_content=b"not csv",
        allowed_mime_types=["text/csv"],
    )
    assert result is False


def test_validate_file_type_csv_content_body():
    """CSV detection should succeed using content heuristics."""
    result = _validate_file_type(
        kind=None,
        file_extension=".csv",
        content_type=None,
        file_content=b"col1,col2\nval1,val2\n",
        allowed_mime_types=["text/csv"],
    )
    assert result is True


def test_validate_file_type_xlsx_detection():
    """XLSX detection should use filetype zip magic."""
    kind = SimpleNamespace(mime="application/zip")
    xlsx_mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    result = _validate_file_type(
        kind=kind,
        file_extension=".xlsx",
        content_type=None,
        file_content=b"",
        allowed_mime_types=[xlsx_mime],
    )
    assert result is True


def test_validate_file_type_fallback_content_type():
    """Fallback to content_type should allow whitelisted MIME."""
    result = _validate_file_type(
        kind=None,
        file_extension=".txt",
        content_type="text/plain",
        file_content=b"hello world",
        allowed_mime_types=["text/plain"],
    )
    assert result is True


def test_is_csv_file_with_content_type():
    """_is_csv_file should accept matching content_type."""
    assert _is_csv_file(".csv", "text/csv", b"ignored") is True


def test_is_csv_file_requires_csv_extension():
    """_is_csv_file should reject non-csv extensions even with csv content."""
    assert _is_csv_file(".txt", "text/csv", b"a,b\n1,2") is False


def test_is_csv_file_rejects_json():
    """_is_csv_file should reject JSON payload."""
    assert _is_csv_file(".csv", None, b'{"key": "value"}') is False


def test_is_csv_file_handles_decode_error():
    """_is_csv_file should return False if content cannot be decoded."""
    assert _is_csv_file(".csv", None, BadContent()) is False


def test_validate_csv_content_consistent_delimiters():
    """_validate_csv_content should detect consistent delimiter usage."""
    assert _validate_csv_content("a,b\n1,2") is True


def test_validate_csv_content_rejects_xml():
    """_validate_csv_content should reject XML payloads."""
    assert _validate_csv_content("<root><row>1</row></root>") is False


def test_validate_csv_content_inconsistent_delimiters():
    """_validate_csv_content should reject inconsistent delimiter usage."""
    assert _validate_csv_content("a,b,c\n1,2\n3") is False


def test_validate_csv_content_handles_empty_lines():
    """_validate_csv_content should reject when no lines are detected."""
    assert _validate_csv_content(EmptyLinesString("")) is False


def test_has_consistent_delimiters_true():
    """_has_consistent_delimiters returns True for well formed CSV sample."""
    assert _has_consistent_delimiters(["a,b,c", "1,2,3"]) is True


def test_has_consistent_delimiters_false():
    """_has_consistent_delimiters returns False for inconsistent samples."""
    assert _has_consistent_delimiters(["a,b,c", "1,2", "no delimiter here"]) is False


def test_is_xlsx_file_by_extension():
    """_is_xlsx_file should accept .xlsx extension."""
    kind = SimpleNamespace(mime="application/zip")
    assert _is_xlsx_file(".xlsx", None, kind) is True


def test_is_xlsx_file_by_content_type():
    """_is_xlsx_file should accept matching content_type."""
    kind = SimpleNamespace(mime="application/zip")
    assert (
        _is_xlsx_file(
            ".zip",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            kind,
        )
        is True
    )


def test_is_xlsx_file_returns_false_when_not_zip():
    """_is_xlsx_file should reject files that are not zip-based."""
    kind = SimpleNamespace(mime="application/pdf")
    assert _is_xlsx_file(".xlsx", None, kind) is False
