"""Utility functions for file uploads and path generation."""

import re
import uuid
from pathlib import Path

from django.db import models


def sanitize_filename(filename: str) -> str:
    """Sanitize filename by removing/replacing problematic characters.

    Args:
        filename: Original filename.

    Returns:
        Sanitized filename safe for filesystem use.
        All hyphens are replaced with underscores to ensure '--' separator is unique.
    """
    # Get filename without extension
    path_obj = Path(filename)
    name_without_ext = path_obj.stem

    # Replace spaces with underscores
    sanitized = name_without_ext.replace(" ", "_")

    # Replace hyphens with underscores (ensures '--' separator is unique)
    sanitized = sanitized.replace("-", "_")

    # Remove or replace special characters (keep alphanumeric, underscores, dots)
    sanitized = re.sub(r"[^a-zA-Z0-9._]", "", sanitized)

    # Remove multiple consecutive dots or underscores
    sanitized = re.sub(r"[._]{2,}", "_", sanitized)

    # Limit length to avoid filesystem issues (keep it reasonable)
    if len(sanitized) > 100:
        sanitized = sanitized[:100]

    return sanitized


def generate_unique_filename(
    instance: models.Model,
    filename: str,
    base_path: str,
) -> str:
    """Generate unique filename preserving original name with UUID separator.

    Args:
        instance: The model instance.
        filename: Original filename from upload.
        base_path: Base directory path (e.g., 'topics/quality', 'sections/methodology').

    Returns:
        Unique file path with original filename and UUID separator.

    Example:
        Input: 'my document.pdf'
        Output: 'topics/quality/my_document--a1b2c3d4-e5f6-7890-abcd-ef1234567890.pdf'

        The frontend can extract the original filename by:
        1. Getting the filename from the path
        2. Splitting on '--' separator
        3. Taking the first part as the original filename
        4. Adding back the extension
    """
    # Get file extension
    ext = Path(filename).suffix

    # Sanitize the original filename
    sanitized_name = sanitize_filename(filename)

    # Generate UUID
    unique_id = uuid.uuid4()

    # Combine sanitized name with UUID using '--' separator
    # This format allows frontend to extract original filename by splitting on '--'
    unique_filename = f"{sanitized_name}--{unique_id}{ext}"

    return f"{base_path}/{unique_filename}"


# Pre-configured upload path functions for common use cases
# These must be actual functions (not closures) for Django migrations to serialize them


def topic_quality_standards_upload_path(instance: models.Model, filename: str) -> str:
    """Generate upload path for topic quality standards files.

    Args:
        instance: Model instance.
        filename: Original filename.

    Returns:
        Unique file path.
    """
    return generate_unique_filename(instance, filename, "topics/quality_standards")


def topic_icon_upload_path(instance: models.Model, filename: str) -> str:
    """Generate upload path for topic icon files.

    Args:
        instance: Model instance.
        filename: Original filename.

    Returns:
        Unique file path.
    """
    return generate_unique_filename(instance, filename, "topics/icons")


def topic_logo_upload_path(instance: models.Model, filename: str) -> str:
    """Generate upload path for topic logo files.

    Args:
        instance: Model instance.
        filename: Original filename.

    Returns:
        Unique file path.
    """
    return generate_unique_filename(instance, filename, "topics/logos")


def topic_banner_upload_path(instance: models.Model, filename: str) -> str:
    """Generate upload path for topic banner files.

    Args:
        instance: Model instance.
        filename: Original filename.

    Returns:
        Unique file path.
    """
    return generate_unique_filename(instance, filename, "topics/banners")


def section_metadata_upload_path(instance: models.Model, filename: str) -> str:
    """Generate upload path for section metadata files.

    Args:
        instance: Model instance.
        filename: Original filename.

    Returns:
        Unique file path.
    """
    return generate_unique_filename(instance, filename, "sections/metadata")


def help_center_media_upload_path(instance: models.Model, filename: str) -> str:
    """Generate upload path for help center media files.

    Args:
        instance: Model instance.
        filename: Original filename.

    Returns:
        Unique file path.
    """
    return generate_unique_filename(instance, filename, "help_center/media")


def researcher_proof_upload_path(instance: models.Model, filename: str) -> str:
    """Generate upload path for researcher application proof documents.

    Args:
        instance: Model instance.
        filename: Original filename.

    Returns:
        Unique file path.
    """
    application_number = getattr(instance, "application_number", None)
    folder_suffix = application_number or "unassigned"
    return generate_unique_filename(
        instance,
        filename,
        f"applications/researcher_proofs/{folder_suffix}",
    )


def request_data_output_upload_path(instance: models.Model, filename: str) -> str:
    """Generate upload path for request data application output attachments.

    Args:
        instance: Model instance.
        filename: Original filename.

    Returns:
        Unique file path.
    """
    application_number = getattr(
        getattr(instance, "application", None),
        "application_number",
        None,
    )
    folder_suffix = application_number or "unassigned"
    return generate_unique_filename(
        instance,
        filename,
        f"applications/request_data_outputs/{folder_suffix}",
    )


def external_entity_excel_template_upload_path(
    instance: models.Model,
    filename: str,
) -> str:
    """Upload path for external-entity Excel workflow original template files."""
    application_number = getattr(
        getattr(instance, "application", None),
        "application_number",
        None,
    )
    folder_suffix = application_number or "unassigned"
    return generate_unique_filename(
        instance,
        filename,
        f"applications/external_entity_excel/{folder_suffix}/templates",
    )


def external_entity_excel_filled_upload_path(
    instance: models.Model,
    filename: str,
) -> str:
    """Upload path for external-entity Excel workflow liaison-filled files."""
    application_number = getattr(
        getattr(instance, "application", None),
        "application_number",
        None,
    )
    folder_suffix = application_number or "unassigned"
    return generate_unique_filename(
        instance,
        filename,
        f"applications/external_entity_excel/{folder_suffix}/filled",
    )


def calendar_event_image_upload_path(instance: models.Model, filename: str) -> str:
    """Generate upload path for calendar event images.

    Args:
        instance: Model instance.
        filename: Original filename.

    Returns:
        Unique file path.
    """
    return generate_unique_filename(instance, filename, "calendar/events/images")
