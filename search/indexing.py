"""Indexing utilities for semantic search.

Responsibilities
----------------
- Per-provider *text builders* that concatenate the relevant text fields of a
  content object into a single string suitable for embedding.
- ``index_content_object``: loads the object, embeds its text, then upserts a
  ``SearchEmbedding`` row (skipping if unchanged).
- ``deactivate_embeddings_for_object``: marks a row ``is_active=False`` when
  content is archived or removed from the public search surface.

The heavy work (embedding computation) is deliberately synchronous so that the
Celery task wrapper in ``search/tasks.py`` owns the async boundary.
"""

from __future__ import annotations

import hashlib
import logging
from typing import Any, Callable, Literal

from django.db import transaction

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Per-provider text builders
# ---------------------------------------------------------------------------


def _build_text_for_content_node(obj: Any) -> str:
    """Concatenate name + description fields for a ContentNode."""
    parts: list[str] = []
    for field in ("name_en", "name_ar", "description_en", "description_ar"):
        value = getattr(obj, field, None)
        if value:
            parts.append(str(value))
    parent = getattr(obj, "parent", None)
    if parent:
        for field in ("name_en", "name_ar"):
            value = getattr(parent, field, None)
            if value:
                parts.append(str(value))
    return " ".join(parts)


def _build_text_for_dataset(obj: Any) -> str:
    """Concatenate name fields for a Dataset, including its parent folder/section."""
    parts: list[str] = []
    for field in ("name_en", "name_ar"):
        value = getattr(obj, field, None)
        if value:
            parts.append(str(value))
    node = getattr(obj, "node", None)
    if node:
        for field in ("name_en", "name_ar"):
            value = getattr(node, field, None)
            if value:
                parts.append(str(value))
        parent = getattr(node, "parent", None)
        if parent:
            for field in ("name_en", "name_ar"):
                value = getattr(parent, field, None)
                if value:
                    parts.append(str(value))
    return " ".join(parts)


def _build_text_for_dashboard(obj: Any) -> str:
    """Concatenate name fields for a Dashboard."""
    parts: list[str] = []
    for field in ("name_en", "name_ar"):
        value = getattr(obj, field, None)
        if value:
            parts.append(str(value))
    return " ".join(parts)


def _build_text_for_kpi(obj: Any) -> str:
    """Concatenate name + description fields for a KPI."""
    parts: list[str] = []
    for field in ("name_en", "name_ar", "description_en", "description_ar"):
        value = getattr(obj, field, None)
        if value:
            parts.append(str(value))
    return " ".join(parts)


def _build_text_for_kpi_with_trends(obj: Any) -> str:
    """Concatenate name + description + source fields for a KPIWithTrends."""
    parts: list[str] = []
    for field in (
        "name_en",
        "name_ar",
        "description_en",
        "description_ar",
        "source_en",
        "source_ar",
    ):
        value = getattr(obj, field, None)
        if value:
            parts.append(str(value))
    return " ".join(parts)


# Maps provider name -> text builder callable
TEXT_BUILDERS: dict[str, Callable[[Any], str]] = {
    "content_nodes": _build_text_for_content_node,
    "datasets": _build_text_for_dataset,
    "dashboards": _build_text_for_dashboard,
    "kpis": _build_text_for_kpi,
    "kpi_with_trends": _build_text_for_kpi_with_trends,
}

# Maps provider name -> Django app_label.ModelName
PROVIDER_MODEL_MAP: dict[str, str] = {
    "content_nodes": "content.ContentNode",
    "datasets": "superset_integration.Dataset",
    "dashboards": "superset_integration.Dashboard",
    "kpis": "kpi.KPI",
    "kpi_with_trends": "kpi.KPIWithTrends",
}

# Maps provider name -> select_related fields for that model.
PROVIDER_SELECT_RELATED_MAP: dict[str, tuple[str, ...]] = {
    "content_nodes": ("parent",),
    "datasets": ("node", "node__parent"),
    "dashboards": (),
    "kpis": (),
    "kpi_with_trends": (),
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _compute_text_hash(text: str) -> str:
    """Return a hex SHA-256 digest of the text (64 chars)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _load_object(provider: str, object_id: str) -> Any | None:
    """Load the model instance for *provider* / *object_id*, or ``None``."""
    dotted = PROVIDER_MODEL_MAP.get(provider)
    if not dotted:
        logger.warning("Unknown provider '%s'; cannot load object.", provider)
        return None

    app_label, model_name = dotted.rsplit(".", 1)
    from django.apps import apps

    model_class = apps.get_model(app_label, model_name)
    related_fields = PROVIDER_SELECT_RELATED_MAP.get(provider, ())

    try:
        qs = model_class.objects.all()
        if related_fields:
            qs = qs.select_related(*related_fields)
        return qs.get(id=object_id)
    except model_class.DoesNotExist:
        logger.warning("Object %s/%s not found; skipping index.", provider, object_id)
        return None
    except Exception:
        logger.exception("Error loading %s/%s for indexing.", provider, object_id)
        return None


# ---------------------------------------------------------------------------
# Public indexing API
# ---------------------------------------------------------------------------


def index_content_object(
    provider: str,
    object_id: str,
    previous_object_id: str | None = None,
) -> Literal["indexed", "skipped", "error"]:
    """Compute an embedding for the given object and upsert into ``SearchEmbedding``.

    If ``previous_object_id`` is supplied, the corresponding row is marked as
    ``is_latest_published=False`` and ``is_active=False`` (kept for history,
    excluded from search).

    The upsert is skipped when the text hash is identical to the stored one,
    so re-publishing unchanged content is cheap.

    Parameters
    ----------
    provider:
        Provider key (e.g. ``"content_nodes"``).
    object_id:
        ULID primary key of the newly published object.
    previous_object_id:
        Optional ULID of the superseded version.  Pass ``None`` for first-time
        publishes.
    """
    from search.models import SearchEmbedding
    from search.semantic import embed_passage_text

    builder = TEXT_BUILDERS.get(provider)
    if not builder:
        logger.warning("No text builder for provider '%s'; skipping.", provider)
        return "error"

    obj = _load_object(provider, object_id)
    if obj is None:
        return "error"

    text = builder(obj)
    if not text.strip():
        logger.warning("Empty text for %s/%s; skipping index.", provider, object_id)
        return "skipped"

    h = _compute_text_hash(text)

    # Short-circuit if the embedding is already current
    existing = SearchEmbedding.objects.filter(
        provider=provider,
        object_id=object_id,
        language="multi",
    ).first()
    if existing and existing.text_hash == h and existing.is_latest_published:
        logger.debug(
            "Embedding for %s/%s is already up-to-date; skipping.",
            provider,
            object_id,
        )
        return "skipped"

    embedding = embed_passage_text(text)

    with transaction.atomic():
        # Mark the superseded version as inactive / not-latest
        if previous_object_id:
            updated = SearchEmbedding.objects.filter(
                provider=provider,
                object_id=previous_object_id,
                language="multi",
                is_latest_published=True,
            ).update(is_latest_published=False, is_active=False)
            if updated:
                logger.debug(
                    "Marked previous embedding %s/%s as inactive.",
                    provider,
                    previous_object_id,
                )

        # Upsert the new embedding
        SearchEmbedding.objects.update_or_create(
            provider=provider,
            object_id=object_id,
            language="multi",
            defaults={
                "text_hash": h,
                "embedding": embedding,
                "is_active": True,
                "is_latest_published": True,
            },
        )

    logger.info(
        "Indexed %s/%s for semantic search (provider=%s).",
        provider,
        object_id,
        provider,
    )
    return "indexed"


def deactivate_embeddings_for_object(provider: str, object_id: str) -> None:
    """Mark the embedding for *object_id* as inactive (e.g. on archive/unpublish)."""
    from search.models import SearchEmbedding

    updated = SearchEmbedding.objects.filter(
        provider=provider,
        object_id=object_id,
    ).update(is_active=False, is_latest_published=False)
    if updated:
        logger.info(
            "Deactivated %d embedding(s) for %s/%s.",
            updated,
            provider,
            object_id,
        )
