"""Storage configuration for media and static files.

This module configures django-storages with MinIO support.
MinIO is enabled by default (USE_MINIO=True) but can be disabled for tests.
"""

import os
from pathlib import Path

import environ

# Build paths inside the project like this: BASE_DIR / 'subdir'.
# storage.py is in core/settings/components/, so we need 4 levels up to reach project root
# common.py defines BASE_DIR with 3 levels (core/settings/common.py -> project root)
# Since storage.py is one level deeper, we need 4 levels
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent

environ.Env.read_env(os.path.join(BASE_DIR, ".env"))
env = environ.Env(
    USE_MINIO=(bool, True),  # Default to True, can be disabled for tests
    MINIO_ENDPOINT=(str, "localhost:9000"),
    MINIO_ACCESS_KEY=(str, ""),
    MINIO_SECRET_KEY=(str, ""),
    MINIO_BUCKET_NAME=(str, "jindc-media"),
    MINIO_USE_SSL=(bool, False),
    # External MinIO (for Parquet exports, etc.)
    EXTERNAL_MINIO_ENDPOINT=(str, "localhost:9000"),
    EXTERNAL_MINIO_ACCESS_KEY=(str, ""),
    EXTERNAL_MINIO_SECRET_KEY=(str, ""),
    EXTERNAL_MINIO_BUCKET_NAME=(str, "jindc-external-parquet"),
    EXTERNAL_MINIO_USE_SSL=(bool, False),
)

# Feature flag - defaults to True (MinIO enabled)
USE_MINIO = env("USE_MINIO")

if USE_MINIO:
    # MinIO/S3 Storage Configuration
    # Production and development use MinIO by default

    # MinIO Configuration
    AWS_ACCESS_KEY_ID = env("MINIO_ACCESS_KEY")
    AWS_SECRET_ACCESS_KEY = env("MINIO_SECRET_KEY")
    AWS_STORAGE_BUCKET_NAME = env("MINIO_BUCKET_NAME")
    AWS_S3_ENDPOINT_URL = (
        f"{'https' if env('MINIO_USE_SSL') else 'http'}://{env('MINIO_ENDPOINT')}"
    )
    AWS_S3_USE_SSL = env("MINIO_USE_SSL")

    # Custom domain for MinIO - construct proper URL with bucket name
    # Format: http://localhost:9000/bucket-name
    AWS_S3_CUSTOM_DOMAIN = f"{env('MINIO_ENDPOINT')}/{env('MINIO_BUCKET_NAME')}"
    AWS_S3_URL_PROTOCOL = "https:" if env("MINIO_USE_SSL") else "http:"

    # Disable AWS-specific features
    AWS_S3_REGION_NAME = None  # MinIO doesn't use regions
    AWS_QUERYSTRING_AUTH = False  # Don't add auth params to URLs
    AWS_S3_FILE_OVERWRITE = False  # Don't overwrite files with same name
    AWS_DEFAULT_ACL = None  # Use bucket's default ACL
    AWS_S3_VERIFY = env("MINIO_USE_SSL")  # Only verify SSL if using SSL
    AWS_S3_ADDRESSING_STYLE = "path"  # Use path-style URLs (required for MinIO)

    # S3 Object Parameters
    AWS_S3_OBJECT_PARAMETERS = {
        "CacheControl": "max-age=86400",  # Cache for 1 day
    }

    # External MinIO / S3 for Parquet exports (e.g., external-entity Excel workflow)
    EXTERNAL_MINIO_PARQUET_BUCKET = env("EXTERNAL_MINIO_BUCKET_NAME")
    EXTERNAL_MINIO_ENDPOINT_URL = (
        f"{'https' if env('EXTERNAL_MINIO_USE_SSL') else 'http'}://"
        f"{env('EXTERNAL_MINIO_ENDPOINT')}"
    )
    EXTERNAL_MINIO_ACCESS_KEY = env("EXTERNAL_MINIO_ACCESS_KEY")
    EXTERNAL_MINIO_SECRET_KEY = env("EXTERNAL_MINIO_SECRET_KEY")
    EXTERNAL_MINIO_VERIFY = env(
        "EXTERNAL_MINIO_USE_SSL",
    )  # Only verify SSL if using SSL

    # Storage backends - using custom proxied storage
    STORAGES = {
        "default": {
            "BACKEND": "storage_utils.backends.ProxiedS3Storage",
            "OPTIONS": {
                "location": "media",
                "file_overwrite": False,
            },
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }

    # Media files will be served through Django proxy (not directly from MinIO)
    # This URL should match your proxy endpoint in storage_utils/urls.py
    MEDIA_URL = "/media/"

else:
    # Local Filesystem Storage Configuration (for tests)
    MEDIA_URL = "/media/"
    MEDIA_ROOT = BASE_DIR / "media"

    # Default storage configuration
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }

# Note: STATIC_URL and STATIC_ROOT are already defined in common.py
# No need to redefine them here
