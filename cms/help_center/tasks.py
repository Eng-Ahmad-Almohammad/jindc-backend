"""Celery tasks for help center file management."""

import logging

from celery import shared_task

from storage_utils.backends import ProxiedS3DownloadStorage
from storage_utils.utils import delete_file_from_storage as delete_file

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="cms.help_center.tasks.delete_file_from_storage",
    ignore_result=True,
    max_retries=3,
)
def delete_file_from_storage(self: "delete_file_from_storage", file_path: str) -> None:
    """Delete a file from MinIO storage.

    Args:
        self: The Celery task instance.
        file_path: The path of the file to delete in storage.
    """
    try:
        delete_file(file_path, ProxiedS3DownloadStorage)
    except Exception as exc:
        logger.error(f"Error deleting file {file_path}: {str(exc)}")
        # Retry the task if it fails
        raise self.retry(exc=exc, countdown=60)  # Retry after 60 seconds
