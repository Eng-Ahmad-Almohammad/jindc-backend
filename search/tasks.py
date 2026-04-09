"""Celery tasks for semantic search indexing."""

from __future__ import annotations

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    max_retries=3,
    ignore_result=True,
    name="search.tasks.index_content_for_semantic_search_async",
)
def index_content_for_semantic_search_async(
    self: object,
    provider: str,
    object_id: str,
    previous_object_id: str | None = None,
) -> None:
    """Compute a semantic embedding for a newly published content object.

    Enqueued inside ``publish_content_version`` via ``transaction.on_commit``
    so the worker always operates on committed data.

    Args:
        self: The task instance.
        provider: Search provider key, e.g. ``"content_nodes"``.
        object_id: ULID primary key of the newly published version.
        previous_object_id: Optional ULID of the superseded version.  When
            supplied the old embedding is marked inactive.
    """
    from search.indexing import index_content_object

    try:
        index_content_object(
            provider=provider,
            object_id=object_id,
            previous_object_id=previous_object_id,
        )
    except Exception as exc:
        logger.exception(
            "Semantic indexing failed for provider=%s, object_id=%s (attempt %d).",
            provider,
            object_id,
            self.request.retries + 1,  # type: ignore[attr-defined]
        )
        raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))  # type: ignore[attr-defined]


@shared_task(
    bind=True,
    max_retries=3,
    ignore_result=True,
    name="search.tasks.deactivate_semantic_embedding_async",
)
def deactivate_semantic_embedding_async(
    self: object,
    provider: str,
    object_id: str,
) -> None:
    """Mark the embedding for an archived/unpublished object as inactive."""
    from search.indexing import deactivate_embeddings_for_object

    try:
        deactivate_embeddings_for_object(provider=provider, object_id=object_id)
    except Exception as exc:
        logger.exception(
            "Failed to deactivate embedding for provider=%s, object_id=%s.",
            provider,
            object_id,
        )
        raise self.retry(exc=exc, countdown=60 * (self.request.retries + 1))  # type: ignore[attr-defined]
