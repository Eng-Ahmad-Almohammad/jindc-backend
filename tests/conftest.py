"""Root conftest.py for shared test fixtures across all test modules."""

import pytest
from django.conf import settings
from rest_framework.test import APIClient


@pytest.fixture
def api_client() -> APIClient:
    """Return an API client for making requests."""
    return APIClient()


@pytest.fixture
def use_local_storage(settings: settings) -> settings:
    """Override storage settings to use local filesystem in tests.

    Note: USE_MINIO is already set to False in core/test_settings.py,
    so this fixture is mainly for documentation or explicit overrides.
    """
    settings.USE_MINIO = False
    settings.MEDIA_ROOT = settings.BASE_DIR / "test_media"
    settings.MEDIA_URL = "/media/"
    return settings
