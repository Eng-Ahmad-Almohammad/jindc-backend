"""Storage utils utilities."""

import logging
from typing import Type

import boto3
from django.conf import settings
from storages.backends.s3boto3 import S3Boto3Storage

logger = logging.getLogger(__name__)


# Initialize boto3 client for S3/MinIO
def get_s3_client() -> boto3.client:
    """Get a boto3 client for S3/MinIO."""
    return boto3.client(
        "s3",
        endpoint_url=settings.AWS_S3_ENDPOINT_URL,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=getattr(settings, "AWS_S3_REGION_NAME", None),
    )


# ===========================
# 1️⃣ Presigned URL Utilities
# ===========================


def generate_presigned_put_url(bucket: str, key: str, expires_in: int = 600) -> str:
    """Generate a presigned URL for uploading a file (PUT)."""
    s3 = get_s3_client()
    url = s3.generate_presigned_url(
        "put_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=expires_in,
    )
    logger.info(
        "Generated presigned PUT URL",
        extra={
            "event": "storage_utils.presigned_url.generated.put",
            "bucket": bucket,
            "key": key,
            "expires_in": expires_in,
        },
    )
    return url


def generate_presigned_get_url(bucket: str, key: str, expires_in: int = 900) -> str:
    """Generate a presigned URL for downloading a file (GET)."""
    s3 = get_s3_client()
    url = s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=expires_in,
    )
    logger.info(
        "Generated presigned GET URL",
        extra={
            "event": "storage_utils.presigned_url.generated.get",
            "bucket": bucket,
            "key": key,
            "expires_in": expires_in,
        },
    )
    return url


# ===========================
# 2️⃣ File Deletion Utilities
# ===========================


def delete_file_from_storage(
    file_path: str,
    storage_class: Type[S3Boto3Storage],
) -> None:
    """Delete a file from MinIO storage.

    Args:
        file_path: The path of the file to delete in storage.
        storage_class: The storage class to use (ProxiedS3MediaStorage or ProxiedS3DownloadStorage).

    Raises:
        Exception: If file deletion fails (caller should handle retries).
    """
    if not file_path:
        logger.warning(
            "Storage delete skipped: empty file path",
            extra={
                "event": "storage_utils.delete.skipped.empty_path",
                "storage_class": storage_class.__name__,
            },
        )
        return

    storage = storage_class()
    if storage.exists(file_path):
        storage.delete(file_path)
        logger.info(
            "File deleted from storage",
            extra={
                "event": "storage_utils.delete.succeeded",
                "file_path": file_path,
                "storage_class": storage_class.__name__,
            },
        )
    else:
        logger.warning(
            "Storage delete skipped: file does not exist",
            extra={
                "event": "storage_utils.delete.skipped.not_found",
                "file_path": file_path,
                "storage_class": storage_class.__name__,
            },
        )
