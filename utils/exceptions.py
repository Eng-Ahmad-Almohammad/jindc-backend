"""Exceptions used in the application."""

from django.utils.translation import gettext_lazy as _


class FileSizeExceededError(Exception):
    """Exception raised when an uploaded file exceeds the maximum allowed size.

    Args:
        max_size_mb (int): The maximum allowed file size in megabytes.
    """

    def __init__(self: "FileSizeExceededError", max_size_mb: int) -> None:
        """Initialize the exception with a message indicating the maximum size."""
        self.message = _("The file size must not exceed %(max_size_mb)s MB.") % {
            "max_size_mb": max_size_mb,
        }
        super().__init__(self.message)


class InvalidFileTypeError(Exception):
    """Exception raised when an uploaded file has an unsupported file type.

    Args:
        allowed_types (list[str]): A list of allowed file type strings (e.g., ['jpg', 'png']).
    """

    def __init__(self: "InvalidFileTypeError", allowed_types: list[str]) -> None:
        """Initialize the exception with a message indicating the allowed file types."""
        base_message = _(
            "Invalid file type. Only the following types are allowed: %(types)s",
        )
        self.message = base_message % {"types": ", ".join(allowed_types)}
        super().__init__(self.message)
