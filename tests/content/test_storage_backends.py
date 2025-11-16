"""Unit tests for storage backend initialization logic."""

from unittest import mock

import pytest
from django.test import override_settings

from content import models as content_models


@override_settings(USE_MINIO=False)
@pytest.mark.django_db
def test_initialize_storage_backends_defaults_to_none():
    """When MinIO is disabled, storages should default to None."""
    media, download = content_models._initialize_storage_backends()
    assert media is None
    assert download is None


@override_settings(USE_MINIO=True)
@pytest.mark.django_db
def test_initialize_storage_backends_minio_enabled():
    """When MinIO is enabled, storages should be instantiated."""
    with mock.patch(
        "storage_utils.backends.ProxiedS3MediaStorage"
    ) as media_cls, mock.patch(
        "storage_utils.backends.ProxiedS3DownloadStorage",
    ) as download_cls:
        media_instance = object()
        download_instance = object()
        media_cls.return_value = media_instance
        download_cls.return_value = download_instance

        media, download = content_models._initialize_storage_backends()

    assert media is media_instance
    assert download is download_instance
