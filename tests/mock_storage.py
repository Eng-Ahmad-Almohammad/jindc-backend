"""Mock storage backend for tests.

This storage backend doesn't actually save files to disk,
preventing the creation of test_media folders and files.
"""

from datetime import datetime
from typing import Any

from django.core.files.base import ContentFile, File
from django.core.files.storage import Storage


class MockStorage(Storage):
    """Mock storage that doesn't actually save files.

    All file operations are simulated without touching the filesystem.
    """

    def __init__(self: "MockStorage", *args: Any, **kwargs: Any) -> None:
        """Initialize the mock storage."""
        super().__init__(*args, **kwargs)
        self._files: dict[str, bytes] = {}  # In-memory file registry

    def _save(self: "MockStorage", name: str, content: File) -> str:
        """Simulate saving a file by storing it in memory."""
        # Store the file content in memory
        self._files[name] = content.read() if hasattr(content, "read") else content
        return name

    def _open(self: "MockStorage", name: str, mode: str = "rb") -> ContentFile:
        """Simulate opening a file from memory."""
        if name not in self._files:
            raise FileNotFoundError(f"File not found: {name}")
        return ContentFile(self._files[name])

    def delete(self: "MockStorage", name: str) -> None:
        """Simulate deleting a file."""
        self._files.pop(name, None)

    def exists(self: "MockStorage", name: str) -> bool:
        """Check if a file exists in memory."""
        return name in self._files

    def listdir(self: "MockStorage", path: str) -> tuple[list, list[str]]:
        """List files in memory (simplified)."""
        return [], list(self._files.keys())

    def size(self: "MockStorage", name: str) -> int:
        """Return the size of a file."""
        if name not in self._files:
            raise FileNotFoundError(f"File not found: {name}")
        return len(self._files[name])

    def url(self: "MockStorage", name: str) -> str:
        """Return a fake URL for the file."""
        return f"/media/{name}"

    def get_accessed_time(self: "MockStorage", name: str) -> datetime:
        """Return fake accessed time."""
        return datetime.now()

    def get_created_time(self: "MockStorage", name: str) -> datetime:
        """Return fake created time."""
        return datetime.now()

    def get_modified_time(self: "MockStorage", name: str) -> datetime:
        """Return fake modified time."""
        return datetime.now()
