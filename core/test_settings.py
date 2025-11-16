"""Testing database configurations.

At this module you will add the test database config to septate them
from other configurations.
"""

# Disable MinIO for tests BEFORE importing settings
# This must be set before models are imported
USE_MINIO = False

from core.settings.common import *  # noqa: F403 F401 WPS347 E402
from core.settings.components.rest_framework import *  # noqa: F403 F401 WPS347 E402

DEBUG = True

# Use in-memory database for tests
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    },
}

# Use mock storage backend for tests - no actual files are created
STORAGES = {
    "default": {
        "BACKEND": "tests.mock_storage.MockStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

# Media settings (not actually used since we're using MockStorage)
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "test_media"  # noqa: F405
