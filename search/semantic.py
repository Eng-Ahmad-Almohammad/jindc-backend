"""Semantic embedding utilities for hybrid search.

This module provides:
- Singleton embedding model loading (lazy, thread-safe via GIL for CPython).
- Text embedding for documents (``embed_passage_text``) and queries (``embed_query_text``).
- ANN candidate retrieval from the ``SearchEmbedding`` table via pgvector.
- Score-blending helper (``blend_with_semantic``) used by each search provider.

The default model is ``intfloat/multilingual-e5-small`` (384-dim, bilingual
English/Arabic friendly).  It requires a ``"query: "`` / ``"passage: "`` prefix
which is applied automatically.

All public functions are no-ops (or safe fallbacks) when
``SEARCH_SEMANTIC_ENABLED=False`` or when the ``sentence_transformers``
package is unavailable – the callers never need to guard for that.
"""

from __future__ import annotations

import logging
import tarfile
from pathlib import Path
from typing import Any, Callable

from django.conf import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Singleton embedding model
# ---------------------------------------------------------------------------

_EMBEDDING_MODEL: Any = None


def _is_sentence_transformer_dir(path: Path) -> bool:
    """Return True if path looks like a SentenceTransformer model directory."""
    # SentenceTransformer exports typically contain modules.json at the root.
    if (path / "modules.json").exists():
        return True
    # Plain HF model dirs may contain config.json at root.
    if (path / "config.json").exists():
        return True
    return False


def _find_model_dir_in_cache(cache_dir: Path) -> Path | None:
    """Find the most likely model directory inside cache_dir."""
    if _is_sentence_transformer_dir(cache_dir):
        return cache_dir

    for child in sorted(cache_dir.iterdir()):
        if (
            child.is_dir()
            and child.name != "__MACOSX"
            and _is_sentence_transformer_dir(child)
        ):
            return child
    return None


def _download_model_from_minio() -> str | None:  # noqa: C901
    """Download and extract model artifact from MinIO into local cache dir.

    Expects a tar.gz artifact containing a SentenceTransformer directory with
    files like ``config.json`` and model weights.
    """
    if not getattr(settings, "SEMANTIC_MODEL_MINIO_ENABLED", False):
        return None

    endpoint = getattr(settings, "SEMANTIC_MODEL_MINIO_ENDPOINT", "")
    access_key = getattr(settings, "SEMANTIC_MODEL_MINIO_ACCESS_KEY", "")
    secret_key = getattr(settings, "SEMANTIC_MODEL_MINIO_SECRET_KEY", "")
    bucket = getattr(settings, "SEMANTIC_MODEL_MINIO_BUCKET", "")
    object_key = getattr(settings, "SEMANTIC_MODEL_MINIO_OBJECT_KEY", "")
    use_ssl = bool(getattr(settings, "SEMANTIC_MODEL_MINIO_USE_SSL", False))
    cache_dir = Path(
        getattr(settings, "SEMANTIC_MODEL_CACHE_DIR", "/tmp/semantic-model"),
    )
    if not all([endpoint, access_key, secret_key, bucket, object_key]):
        logger.warning(
            "Semantic MinIO model source is enabled but configuration is incomplete.",
        )
        return None

    cache_dir.mkdir(parents=True, exist_ok=True)
    marker = cache_dir / ".ready"
    if marker.exists():
        # Marker stores the resolved model dir path.
        try:
            marker_path = marker.read_text(encoding="utf-8").strip()
            if marker_path and Path(marker_path).exists():
                return marker_path
        except Exception:
            logger.debug("Failed to read semantic model marker file.")

        # Backward compatibility: old marker might not store path.
        discovered = _find_model_dir_in_cache(cache_dir)
        if discovered:
            marker.write_text(str(discovered), encoding="utf-8")
            return str(discovered)

    archive_path = cache_dir / "model.tar.gz"
    endpoint_url = f"{'https' if use_ssl else 'http'}://{endpoint}"

    try:
        import boto3

        client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
        )
        logger.info(
            "Downloading semantic model artifact from MinIO: s3://%s/%s",
            bucket,
            object_key,
        )
        client.download_file(bucket, object_key, str(archive_path))

        with tarfile.open(archive_path, "r:gz") as tar:
            tar.extractall(path=cache_dir)

        model_dir = _find_model_dir_in_cache(cache_dir) or cache_dir

        # Lightweight sanity check.
        if not _is_sentence_transformer_dir(model_dir):
            logger.warning(
                "Extracted semantic model directory does not look valid: %s",
                model_dir,
            )

        marker.write_text(str(model_dir), encoding="utf-8")
        try:
            archive_path.unlink(missing_ok=True)
        except Exception:
            logger.debug("Could not remove temporary model archive: %s", archive_path)

        return str(model_dir)
    except Exception:
        logger.exception("Failed to download/extract semantic model from MinIO.")
        return None


def _resolve_model_source() -> str:
    """Resolve model source path/name in this priority.

    1) ``SEMANTIC_MODEL_LOCAL_PATH`` when present and exists.
    2) MinIO artifact download when enabled and successful.
    3) ``SEMANTIC_EMBEDDING_MODEL`` (HF model ID or local path).
    """
    local_path = str(getattr(settings, "SEMANTIC_MODEL_LOCAL_PATH", "") or "").strip()
    if local_path and Path(local_path).exists():
        return local_path

    minio_path = _download_model_from_minio()
    if minio_path:
        return minio_path

    return getattr(
        settings,
        "SEMANTIC_EMBEDDING_MODEL",
        "intfloat/multilingual-e5-small",
    )


def _get_model() -> Any:
    """Return the (lazily loaded) SentenceTransformer instance."""
    global _EMBEDDING_MODEL  # noqa: PLW0603
    if _EMBEDDING_MODEL is None:
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore[import]
        except ImportError:
            logger.error(
                "sentence-transformers is not installed. "
                "Run: pip install sentence-transformers",
            )
            raise
        model_source = _resolve_model_source()
        logger.info("Loading semantic embedding model from: %s", model_source)
        _EMBEDDING_MODEL = SentenceTransformer(model_source)
    return _EMBEDDING_MODEL


def _zero_vector() -> list[float]:
    """Return a zero vector of the configured dimension (used as fallback)."""
    dim = getattr(settings, "SEMANTIC_EMBEDDING_DIMENSION", 384)
    return [0.0] * dim


def _uses_e5_prefixes() -> bool:
    """Return True when configured model expects E5 query/passage prefixes."""
    model_name = str(
        getattr(settings, "SEMANTIC_EMBEDDING_MODEL", "intfloat/multilingual-e5-small"),
    ).lower()
    return "multilingual-e5" in model_name or model_name.endswith("/e5-small")


# ---------------------------------------------------------------------------
# Public embedding functions
# ---------------------------------------------------------------------------


def embed_passage_text(text: str) -> list[float]:
    """Embed a document passage for storage in the index.

    The ``intfloat/multilingual-e5`` family expects a ``"passage: "`` prefix
    when encoding documents.  Other models may not need it; swap _get_model()
    and remove the prefix if you change the model.
    """
    text = text.strip()
    if not text:
        return _zero_vector()
    model = _get_model()
    input_text = f"passage: {text}" if _uses_e5_prefixes() else text
    result = model.encode(input_text, normalize_embeddings=True)
    return result.tolist()


def embed_query_text(text: str) -> list[float]:
    """Embed a search query for ANN retrieval.

    Uses a ``"query: "`` prefix as required by the multilingual-e5 family.
    """
    text = text.strip()
    if not text:
        return _zero_vector()
    model = _get_model()
    input_text = f"query: {text}" if _uses_e5_prefixes() else text
    result = model.encode(input_text, normalize_embeddings=True)
    return result.tolist()


# ---------------------------------------------------------------------------
# ANN retrieval
# ---------------------------------------------------------------------------


def get_semantic_candidates(
    provider: str,
    query_embedding: list[float],
    limit: int = 100,
) -> list[tuple[str, float]]:
    """Return ``(object_id, cosine_similarity)`` pairs for the top ANN hits.

    Only rows where ``is_latest_published=True`` and ``is_active=True`` are
    considered, keeping the result set aligned with the lexical published-only
    guard in each provider.

    Cosine *similarity* is returned (higher = more similar).  pgvector stores
    cosine *distance* (= 1 − similarity) so we invert it.
    """
    from pgvector.django import CosineDistance  # type: ignore[import]

    from search.models import SearchEmbedding

    qs = (
        SearchEmbedding.objects.filter(
            provider=provider,
            is_latest_published=True,
            is_active=True,
        )
        .annotate(distance=CosineDistance("embedding", query_embedding))
        .order_by("distance")[:limit]
    )
    return [(row.object_id, max(0.0, 1.0 - float(row.distance))) for row in qs]


# ---------------------------------------------------------------------------
# Score blending
# ---------------------------------------------------------------------------


def blend_with_semantic(
    provider_name: str,
    query: str,
    lexical_results: list[dict],
    fetch_by_ids: Callable[[list[str]], list[dict]],
    limit: int,
    **filters: Any,
) -> list[dict]:
    """Merge lexical search results with semantic ANN candidates.

    Algorithm
    ---------
    1. Embed the query and retrieve ANN candidates from ``SearchEmbedding``.
    2. Normalise lexical ``rank`` values to [0, 1].
    3. Compute a blended score: ``lex_weight * norm_lex + sem_weight * sem_sim``.
    4. For semantic-only candidates (absent from lexical results) whose cosine
       similarity exceeds a minimum threshold, fetch the objects via
       ``fetch_by_ids`` (which must apply publish/filter guards) and include
       them with a score of ``sem_weight * sem_sim``.
    5. Sort by blended score and return at most ``limit`` results.

    Falls back to the raw ``lexical_results`` on any error so callers are
    never broken by semantic unavailability.

    Parameters
    ----------
    provider_name:
        Provider key used to scope ANN retrieval (e.g. ``"content_nodes"``).
    query:
        Raw user search string.
    lexical_results:
        Serialized result dicts already returned by the lexical search path.
    fetch_by_ids:
        Callable taking a list of object ID strings.  Must apply the same
        publish/filter guards as the lexical path and return serialized dicts.
    limit:
        Maximum number of results to return.
    filters:
        Additional filter kwargs forwarded verbatim to ``fetch_by_ids``.
    """
    lex_weight: float = getattr(settings, "SEMANTIC_LEXICAL_WEIGHT", 0.65)
    sem_weight: float = getattr(settings, "SEMANTIC_SEMANTIC_WEIGHT", 0.35)
    candidate_limit: int = getattr(settings, "SEMANTIC_CANDIDATE_LIMIT", 100)
    # Base minimum cosine similarity for semantic-only candidates.
    sem_only_threshold: float = 0.40
    # Relative gate against the best semantic hit for this query.
    sem_only_relative_ratio: float = 0.85
    # Cap semantic-only additions to reduce noise.
    max_sem_only_candidates: int = 3

    try:
        query_emb = embed_query_text(query)
        sem_candidates = get_semantic_candidates(
            provider_name,
            query_emb,
            candidate_limit,
        )
    except Exception:
        logger.exception(
            "Semantic blend failed for provider=%s; falling back to lexical results.",
            provider_name,
        )
        return lexical_results

    if not sem_candidates:
        return lexical_results

    sem_scores: dict[str, float] = dict(sem_candidates)

    # Normalise lexical ranks to [0, 1]
    max_lex: float = (
        max((r.get("rank", 0.0) for r in lexical_results), default=1.0) or 1.0
    )
    result_map: dict[str, dict] = {}
    for item in lexical_results:
        oid = str(item["id"])
        lex_norm = (item.get("rank", 0.0) / max_lex) * lex_weight
        sem_boost = sem_scores.get(oid, 0.0) * sem_weight
        result_map[oid] = {**item, "rank": round(lex_norm + sem_boost, 6)}

    # Fetch semantic-only candidates that pass absolute + relative thresholds.
    max_sem_score = max((score for _, score in sem_candidates), default=0.0)
    dynamic_sem_floor = max(sem_only_threshold, max_sem_score * sem_only_relative_ratio)
    sem_only_candidates = [
        (oid, score)
        for oid, score in sem_candidates
        if oid not in result_map and score >= dynamic_sem_floor
    ]
    sem_only_candidates = sorted(
        sem_only_candidates,
        key=lambda x: x[1],
        reverse=True,
    )[:max_sem_only_candidates]
    sem_only_ids = [oid for oid, _ in sem_only_candidates]
    if sem_only_ids:
        try:
            for item in fetch_by_ids(sem_only_ids, **filters):
                oid = str(item["id"])
                sem = sem_scores.get(oid, 0.0) * sem_weight
                result_map[oid] = {**item, "rank": round(sem, 6)}
        except Exception:
            logger.exception(
                "Failed to fetch semantic-only candidates for provider=%s.",
                provider_name,
            )

    blended = sorted(
        result_map.values(),
        key=lambda x: x.get("rank", 0.0),
        reverse=True,
    )
    return blended[:limit]
