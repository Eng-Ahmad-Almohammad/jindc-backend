"""Content node search provider."""

from typing import Any, Dict, Optional

from django.contrib.contenttypes.models import ContentType
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector, TrigramWordSimilarity
from django.db import connection
from django.db.models import F, FloatField, Q
from django.db.models.functions import Coalesce
from django.db.models.query import QuerySet

from content.models import ContentNode
from search.utils import (
    build_language_queries,
    contains_arabic,
    get_descendant_node_ids,
    is_short_arabic_query,
    sanitize_search_text,
)
from workflow.models import WorkflowExecutionStatusChoices, WorkflowInstance
from workflow.utils import get_latest_published_versions

from .base import BaseSearchProvider


class ContentNodeSearchProvider(BaseSearchProvider):
    """Content node search provider."""

    name: str = "content_nodes"

    @staticmethod
    def _apply_is_published_filter(
        qs: QuerySet[ContentNode],
        value: bool,
    ) -> QuerySet[ContentNode]:
        """Apply published/unpublished filter using workflow state."""
        if value:
            return get_latest_published_versions(ContentNode, qs)

        content_type = ContentType.objects.get_for_model(ContentNode)
        published_ids = WorkflowInstance.objects.filter(
            content_type=content_type,
            status=WorkflowExecutionStatusChoices.COMPLETED,
        ).values_list("object_id", flat=True)
        return qs.exclude(id__in=published_ids)

    def search(
        self: "ContentNodeSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> list[dict]:
        """Automatically choose the right search backend based on DB engine."""
        engine = connection.vendor
        if engine == "postgresql":
            qs = self._search_postgres(query, limit, **filters)
        else:
            qs = self._search_sqlite(query, limit, **filters)

        return [self._serialize_node(node) for node in qs]

    def _apply_category_filter(
        self: "ContentNodeSearchProvider",
        qs: QuerySet[ContentNode],
        filters: dict,
    ) -> QuerySet[ContentNode]:
        """Filter ContentNodes by category (topic/section) and their descendants."""
        if "categories" not in filters:
            return qs

        category_ids = [
            cat_id.strip()
            for cat_id in filters["categories"].split(",")
            if cat_id.strip()
        ]
        if not category_ids:
            return qs

        # Include both the category nodes AND their descendants
        descendant_ids = get_descendant_node_ids(category_ids)
        all_node_ids = set(category_ids) | descendant_ids

        if not all_node_ids:
            return qs.none()

        return qs.filter(id__in=all_node_ids)

    def _serialize_node(
        self: "ContentNodeSearchProvider",
        node: ContentNode,
    ) -> Dict[str, Any]:
        """Serialize a content node with recursive parent chain."""
        return {
            "id": node.id,
            "type": node.type,
            "title_en": node.name_en,
            "title_ar": node.name_ar,
            "description_en": node.description_en,
            "description_ar": node.description_ar,
            "parent": self._serialize_parent(node.parent),
            "rank": getattr(node, "total_rank", 0.0),
        }

    def _serialize_parent(
        self: "ContentNodeSearchProvider",
        node: Optional[ContentNode],
    ) -> Optional[Dict[str, Any]]:
        """Recursively serialize parent nodes."""
        if node is None:
            return None
        return {
            "id": node.id,
            "type": node.type,
            "title_en": node.name_en,
            "title_ar": node.name_ar,
            "description_en": node.description_en,
            "description_ar": node.description_ar,
            "parent": self._serialize_parent(node.parent),
        }

    # -------------------------------------------------------
    # PostgreSQL Full-Text Search
    # -------------------------------------------------------
    def _search_postgres(
        self: "ContentNodeSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[ContentNode]:
        query_en, query_ar, raw_query_en, raw_query_ar = build_language_queries(query)
        if not query_en and not query_ar:
            return ContentNode.objects.none()

        # 1. FTS Query - use language-specific normalization and prefix rules
        search_query_en = SearchQuery(raw_query_en, config="english", search_type="raw")
        search_query_ar = SearchQuery(raw_query_ar, config="arabic", search_type="raw")

        search_vector_en = SearchVector(
            "name_en",
            weight="A",
            config="english",
        ) + SearchVector("description_en", weight="B", config="english")
        search_vector_ar = SearchVector(
            "name_ar",
            weight="A",
            config="arabic",
        ) + SearchVector("description_ar", weight="B", config="arabic")

        # 2. Annotation with Coalesce to prevent NULL issues
        qs = ContentNode.objects.annotate(
            rank_en=Coalesce(
                SearchRank(search_vector_en, search_query_en),
                0.0,
                output_field=FloatField(),
            ),
            rank_ar=Coalesce(
                SearchRank(search_vector_ar, search_query_ar),
                0.0,
                output_field=FloatField(),
            ),
            word_sim_ar=Coalesce(
                TrigramWordSimilarity(query_ar, "name_ar"),
                0.0,
                output_field=FloatField(),
            ),
            word_sim_en=Coalesce(
                TrigramWordSimilarity(query_en, "name_en"),
                0.0,
                output_field=FloatField(),
            ),
        ).annotate(
            total_rank=(
                (F("rank_en") + F("rank_ar"))
                * 10.0  # Linguistic matches are top priority
                + (F("word_sim_ar") + F("word_sim_en"))
                * 3.0  # Word similarity is secondary
            ),
        )

        # 3. Filtering - Arabic uses lower gates for partial phrase matching in descriptions.
        similarity_threshold_en = 0.6
        if is_short_arabic_query(query):
            similarity_threshold_ar = 0.75
        else:
            similarity_threshold_ar = 0.35 if contains_arabic(query) else 0.6
        rank_threshold_ar = 0.03 if contains_arabic(query) else 0.1

        # Pass if any signal is strong (bilingual: rarely all four are high at once).
        filter_q = (
            Q(rank_ar__gt=rank_threshold_ar)
            | Q(rank_en__gt=0.1)
            | Q(word_sim_ar__gt=similarity_threshold_ar)
            | Q(word_sim_en__gt=similarity_threshold_en)  # noqa: C812
        )
        if contains_arabic(query):
            fallback_query_ar = sanitize_search_text(query)
            # Fallback for Arabic partial phrase tails like "الت" in "مستوى التعليم"
            # when tsquery parsing/stemming is too strict.
            filter_q |= Q(name_ar__icontains=fallback_query_ar) | Q(
                description_ar__icontains=fallback_query_ar,
            )
            # Extra fallback: if UI sends a shortened last token (e.g. "مستوى ت"),
            # require matches for meaningful tokens to preserve recall.
            token_q = Q()
            meaningful_tokens = [
                token for token in fallback_query_ar.split() if len(token) >= 2
            ]
            for token in meaningful_tokens:
                token_q &= Q(name_ar__icontains=token) | Q(
                    description_ar__icontains=token,
                )
            if meaningful_tokens:
                filter_q |= token_q

        qs = qs.filter(filter_q)

        val = filters.get("is_published", True)
        is_published = val.lower() == "true" if isinstance(val, str) else bool(val)
        qs = self._apply_is_published_filter(qs, is_published)

        if "type" in filters:
            qs = qs.filter(type__in=filters["type"].split(","))

        qs = self._apply_category_filter(qs, filters)
        qs = qs.select_related("parent", "parent__parent")
        return qs.order_by("-total_rank")[:limit]

    # -------------------------------------------------------
    # SQLite Fallback Search
    # -------------------------------------------------------
    def _search_sqlite(
        self: "ContentNodeSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[ContentNode]:
        """Fallback for SQLite: simple icontains search."""
        qs = ContentNode.objects.filter(
            Q(name_en__icontains=query)
            | Q(name_ar__icontains=query)
            | Q(description_en__icontains=query)
            | Q(description_ar__icontains=query)  # noqa: C812
        )

        val = filters.get("is_published", True)
        is_published = val.lower() == "true" if isinstance(val, str) else bool(val)
        qs = self._apply_is_published_filter(qs, is_published)

        if "type" in filters:
            qs = qs.filter(type__in=filters["type"].split(","))

        qs = self._apply_category_filter(qs, filters)
        qs = qs.select_related("parent", "parent__parent")
        return qs.order_by("-updated_at")[:limit]

    # -------------------------------------------------------
    # Suggestions (Lightweight Autocomplete)
    # -------------------------------------------------------
    def suggest(
        self: "ContentNodeSearchProvider",
        query: str,
        limit: int = 5,
    ) -> list[dict]:
        """Return lightweight suggestions for autocomplete."""
        if not query or len(query) < 2:
            return []

        # Simple prefix/contains match for speed
        qs = ContentNode.objects.filter(
            Q(name_en__icontains=query) | Q(name_ar__icontains=query)  # noqa: C812
        ).only("id", "type", "name_en", "name_ar")
        qs = self._apply_is_published_filter(qs, True)[:limit]

        return [
            {
                "id": str(node.id),
                "type": node.type,
                "title_en": node.name_en,
                "title_ar": node.name_ar,
            }
            for node in qs
        ]
