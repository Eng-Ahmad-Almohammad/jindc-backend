"""Custom storage backend that proxies MinIO files through Django."""

import logging

from storages.backends.s3boto3 import S3Boto3Storage

logger = logging.getLogger(__name__)


class ProxiedS3MediaStorage(S3Boto3Storage):
    """Storage backend for media files (images, icons) served via /media/ endpoint.

    Use this for files that should be displayed inline (images, videos, etc).
    URLs: /media/<path>
    """

    def url(
        self: "ProxiedS3MediaStorage",
        name: str,
        parameters: dict | None = None,
        expire: int | None = None,
        http_method: str | None = None,
    ) -> str:
        """Return the Django media proxy URL.

        Args:
            name: The file path/key in storage.
            parameters: Not used in proxy mode.
            expire: Not used in proxy mode.
            http_method: Not used in proxy mode.

        Returns:
            Django media proxy URL like /media/<path>
        """
        # Clean the name - remove any leading slashes
        name = name.lstrip("/")
        return f"/media/{name}"

    def _normalize_name(self: "ProxiedS3MediaStorage", name: str) -> str:
        """Normalize the file name by removing the location prefix if present."""
        try:
            return super()._normalize_name(name)
        except Exception:
            logger.warning(
                "Storage name normalization fallback used for media",
                extra={
                    "event": "storage_utils.media.normalize_name.fallback",
                    "name": name,
                },
            )
            return name.lstrip("/")


class ProxiedS3DownloadStorage(S3Boto3Storage):
    """Storage backend for downloadable files (PDFs, documents) served via download endpoint.

    Use this for files that should be downloaded (documents, reports, etc).
    URLs: /api/v1/files/<path>/download/
    """

    def url(
        self: "ProxiedS3DownloadStorage",
        name: str,
        parameters: dict | None = None,
        expire: int | None = None,
        http_method: str | None = None,
    ) -> str:
        """Return the Django download proxy URL.

        Args:
            name: The file path/key in storage.
            parameters: Not used in proxy mode.
            expire: Not used in proxy mode.
            http_method: Not used in proxy mode.

        Returns:
            Django download proxy URL like /api/v1/files/<path>/download/
        """
        # Clean the name - remove any leading slashes
        name = name.lstrip("/")
        return f"/api/v1/files/{name}/download/"

    def _normalize_name(self: "ProxiedS3DownloadStorage", name: str) -> str:
        """Normalize the file name by removing the location prefix if present."""
        try:
            return super()._normalize_name(name)
        except Exception:
            logger.warning(
                "Storage name normalization fallback used for download",
                extra={
                    "event": "storage_utils.download.normalize_name.fallback",
                    "name": name,
                },
            )
            return name.lstrip("/")


# Backward compatibility - default to media storage
ProxiedS3Storage = ProxiedS3MediaStorage
