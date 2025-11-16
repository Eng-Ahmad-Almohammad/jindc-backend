"""Storage utils utilities."""

import boto3
from django.conf import settings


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
    return s3.generate_presigned_url(
        "put_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=expires_in,
    )


def generate_presigned_get_url(bucket: str, key: str, expires_in: int = 900) -> str:
    """Generate a presigned URL for downloading a file (GET)."""
    s3 = get_s3_client()
    return s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=expires_in,
    )
