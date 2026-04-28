"""Utils related to files functionality like validation file."""

import logging
from pathlib import Path
from typing import IO, Optional

import filetype
from django.utils.translation import gettext_lazy as _

from utils.constants import FRIENDLY_FILE_TYPE_MIME_MAP
from utils.exceptions import FileSizeExceededError, InvalidFileTypeError

logger = logging.getLogger(__name__)


def validate_file_by_size_and_mime_type(
    file: IO[bytes],
    max_size_mb: str = 5,
    allowed_types: Optional[list[str]] = None,
) -> None:
    """Validate a file's size and MIME type.

    Args:
        file (IO[bytes]): The file object to validate.
        max_size_mb (int, optional): Maximum allowed file size in megabytes. Defaults to 5.
        allowed_types (list[str], optional): List of allowed file type keys (e.g., ['PDF', 'PNG']).
            These should match keys in FRIENDLY_FILE_TYPE_MIME_MAP.

    Raises:
        FileSizeExceededError: If the file size exceeds the allowed limit.
        ValueError: If any of the provided file types are not supported.
        InvalidFileTypeError: If the file's MIME type does not match allowed types.

    Note:
        This function handles special cases:
        - CSV files: Plain text without magic bytes, validated by extension and content-type
        - XLSX files: ZIP containers, validated by extension and content-type
        - XLS files: Binary format with magic bytes
    """
    if allowed_types is None:
        allowed_types = []

    # Check file size
    if file.size > max_size_mb * 1024 * 1024:
        logger.warning(
            "File validation failed: size exceeded",
            extra={
                "event": "utils.file.validation.failed.size_exceeded",
                "file_name": getattr(file, "name", None),
                "max_size_mb": max_size_mb,
                "file_size_bytes": getattr(file, "size", None),
            },
        )
        raise FileSizeExceededError(max_size_mb)

    # Build allowed MIME types map
    allowed_mime_types = _build_allowed_mime_types(allowed_types)

    # Get file extension and content type
    file_extension = Path(file.name).suffix.lower() if hasattr(file, "name") else ""
    content_type = getattr(file, "content_type", None)

    # Read file content to detect MIME type
    file_content = file.read(261)
    kind = filetype.guess(file_content)
    file.seek(0)  # Reset pointer after reading

    # Validate file type
    is_valid = _validate_file_type(
        kind=kind,
        file_extension=file_extension,
        content_type=content_type,
        file_content=file_content,
        allowed_mime_types=allowed_mime_types,
    )

    if not is_valid:
        logger.warning(
            "File validation failed: invalid file type",
            extra={
                "event": "utils.file.validation.failed.invalid_type",
                "file_name": getattr(file, "name", None),
                "allowed_types": allowed_types,
                "content_type": content_type,
                "detected_mime": getattr(kind, "mime", None),
            },
        )
        raise InvalidFileTypeError(allowed_types)


def _build_allowed_mime_types(allowed_types: list[str]) -> list[str]:
    """Build list of allowed MIME types from friendly type names.

    Args:
        allowed_types: List of friendly type names (e.g., ['PDF', 'PNG'])

    Returns:
        List of MIME types

    Raises:
        ValueError: If any of the provided file types are not supported
    """
    allowed_mime_types = []
    invalid_types = []

    for file_type in allowed_types:
        mime = FRIENDLY_FILE_TYPE_MIME_MAP.get(file_type.upper())
        if mime:
            allowed_mime_types.append(mime)
        else:
            invalid_types.append(file_type)

    if invalid_types:
        logger.warning(
            "File validation failed: unsupported allowed_types provided",
            extra={
                "event": "utils.file.validation.failed.invalid_allowed_types",
                "invalid_types": invalid_types,
            },
        )
        raise ValueError(
            _("Invalid file types passed: %(types)s")
            % {"types": ", ".join(invalid_types)},
        )

    return allowed_mime_types


def _validate_file_type(
    kind: any,
    file_extension: str,
    content_type: str | None,
    file_content: bytes,
    allowed_mime_types: list[str],
) -> bool:
    """Validate file type using multiple detection methods.

    Args:
        kind: filetype detection result
        file_extension: File extension
        content_type: HTTP content-type header
        file_content: First few bytes of file content
        allowed_mime_types: List of allowed MIME types

    Returns:
        True if file type is valid
    """
    # Check magic bytes detection
    if kind and kind.mime in allowed_mime_types:
        return True

    # Check CSV files (no magic bytes)
    if (
        _is_csv_file(file_extension, content_type, file_content)
        and "text/csv" in allowed_mime_types
    ):
        return True

    # Check XLSX files (detected as ZIP)
    xlsx_mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    if (
        _is_xlsx_file(file_extension, content_type, kind)
        and xlsx_mime in allowed_mime_types
    ):
        return True

    # Fallback: trust content-type header
    if content_type in allowed_mime_types:
        return True

    return False


def _is_csv_file(file_extension: str, content_type: str | None, content: bytes) -> bool:
    """Check if file is a CSV file.

    Args:
        file_extension: File extension (e.g., '.csv')
        content_type: HTTP content-type header
        content: First few bytes of file content

    Returns:
        True if file appears to be CSV format
    """
    # Primary check: file extension
    if file_extension != ".csv":
        return False

    # Check content-type if available
    if content_type and content_type in ["text/csv", "application/csv"]:
        return True

    # Content validation
    try:
        decoded = content.decode("utf-8", errors="ignore").strip()
        return _validate_csv_content(decoded)
    except Exception:
        logger.exception(
            "CSV content validation failed during decode/parse",
            extra={
                "event": "utils.file.csv_validation.failed.exception",
                "file_extension": file_extension,
                "content_type": content_type,
            },
        )
        return False


def _validate_csv_content(decoded: str) -> bool:
    """Validate that content appears to be CSV format.

    Args:
        decoded: Decoded file content

    Returns:
        True if content appears to be CSV
    """
    # Reject JSON
    if decoded.startswith(("{", "[")):
        return False

    # Reject XML
    if decoded.startswith("<?xml") or decoded.startswith("<"):
        return False

    # Check for consistent delimiters across lines
    lines = decoded.split("\n")[:5]  # Check first 5 lines
    if len(lines) < 1:
        return False

    return _has_consistent_delimiters(lines)


def _has_consistent_delimiters(lines: list[str]) -> bool:
    """Check if lines have consistent delimiter usage.

    Args:
        lines: List of text lines to check

    Returns:
        True if delimiters are used consistently
    """
    for delimiter in [",", ";", "\t"]:
        delimiter_counts = [line.count(delimiter) for line in lines if line.strip()]
        # Check if delimiter appears consistently (same count in each line)
        if (
            delimiter_counts
            and len(set(delimiter_counts)) <= 2
            and max(delimiter_counts) > 0
        ):
            return True
    return False


def _is_xlsx_file(file_extension: str, content_type: str | None, kind: any) -> bool:
    """Check if file is an XLSX file.

    Args:
        file_extension: File extension (e.g., '.xlsx')
        content_type: HTTP content-type header
        kind: filetype detection result

    Returns:
        True if file appears to be XLSX format
    """
    # XLSX files are ZIP containers, so filetype detects them as ZIP
    if kind and kind.mime == "application/zip":
        # Check if extension or content-type indicates XLSX
        if file_extension == ".xlsx":
            return True
        if (
            content_type
            == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ):
            return True

    return False
