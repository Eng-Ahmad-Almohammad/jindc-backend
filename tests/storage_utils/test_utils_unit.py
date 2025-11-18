"""Unit tests for storage_utils.utils helpers."""

from unittest import mock

import boto3
import pytest
from django.test import override_settings

from storage_utils import utils as storage_utils


@override_settings(
    AWS_S3_ENDPOINT_URL="http://localhost:9000",
    AWS_ACCESS_KEY_ID="minio",
    AWS_SECRET_ACCESS_KEY="minio123",
    AWS_S3_REGION_NAME="us-east-1",
)
@mock.patch("storage_utils.utils.boto3.client")
def test_get_s3_client_uses_settings(mock_client):
    """get_s3_client should initialize boto3 client with Django settings."""
    mock_instance = mock.Mock()
    mock_client.return_value = mock_instance

    client = storage_utils.get_s3_client()

    mock_client.assert_called_once_with(
        "s3",
        endpoint_url="http://localhost:9000",
        aws_access_key_id="minio",
        aws_secret_access_key="minio123",
        region_name="us-east-1",
    )
    assert client is mock_instance


@mock.patch("storage_utils.utils.get_s3_client")
def test_generate_presigned_put_url(mock_get_client):
    """generate_presigned_put_url delegates to boto3 client."""
    s3_mock = mock.Mock()
    mock_get_client.return_value = s3_mock
    s3_mock.generate_presigned_url.return_value = "https://example.com/put"

    url = storage_utils.generate_presigned_put_url("bucket", "key.txt", expires_in=300)

    s3_mock.generate_presigned_url.assert_called_once_with(
        "put_object",
        Params={"Bucket": "bucket", "Key": "key.txt"},
        ExpiresIn=300,
    )
    assert url == "https://example.com/put"


@mock.patch("storage_utils.utils.get_s3_client")
def test_generate_presigned_get_url(mock_get_client):
    """generate_presigned_get_url delegates to boto3 client."""
    s3_mock = mock.Mock()
    mock_get_client.return_value = s3_mock
    s3_mock.generate_presigned_url.return_value = "https://example.com/get"

    url = storage_utils.generate_presigned_get_url("bucket", "key.txt", expires_in=120)

    s3_mock.generate_presigned_url.assert_called_once_with(
        "get_object",
        Params={"Bucket": "bucket", "Key": "key.txt"},
        ExpiresIn=120,
    )
    assert url == "https://example.com/get"
