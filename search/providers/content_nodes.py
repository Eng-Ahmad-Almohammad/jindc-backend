"""Content node search provider."""

import re
from typing import Any, Dict, Optional

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db import connection
from django.db.models import F, Q
from django.db.models.query import QuerySet

from content.models import ContentNode

from .base import BaseSearchProvider


class ContentNodeSearchProvider(BaseSearchProvider):
    """Content node search provider."""

    name: str = "content_nodes"

    def search(
        self: "ContentNodeSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> list[dict]:
        """Automatically choose the right search backend based on DB engine."""
        engine = connection.vendor  # 'postgresql' or 'sqlite'
        if engine == "postgresql":
            qs = self._search_postgres(query, limit, **filters)
        else:
            qs = self._search_sqlite(query, limit, **filters)

        return [self._serialize_node(node) for node in qs]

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
            "rank": getattr(node, "rank", None),  # only set for postgres results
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
        sanitized = re.sub(r"[!&|:<']", "", query)
        if not sanitized.strip():
            return ContentNode.objects.none()

        # Build raw tsquery with prefix search
        terms = sanitized.split()
        raw_query = " & ".join(f"{t}:*" for t in terms)

        search_query_en = SearchQuery(raw_query, config="english", search_type="raw")
        search_query_ar = SearchQuery(raw_query, config="arabic", search_type="raw")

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

        qs = ContentNode.objects.annotate(
            search_en=search_vector_en,
            search_ar=search_vector_ar,
            rank_en=SearchRank(search_vector_en, search_query_en),
            rank_ar=SearchRank(search_vector_ar, search_query_ar),
            rank=F("rank_en") + F("rank_ar"),
        ).filter(Q(search_en=search_query_en) | Q(search_ar=search_query_ar))

        if "type" in filters:
            qs = qs.filter(type__in=filters["type"].split(","))

        qs = qs.select_related("parent", "parent__parent")
        return qs.order_by("-rank")[:limit]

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
        filter_q = Q(name_en__icontains=query)
        filter_q |= Q(name_ar__icontains=query)
        filter_q |= Q(description_en__icontains=query)
        filter_q |= Q(description_ar__icontains=query)
        qs = ContentNode.objects.filter(filter_q)

        if "type" in filters:
            qs = qs.filter(type__in=filters["type"].split(","))

        qs = qs.select_related("parent", "parent__parent")
        return qs.order_by("-updated_at")[:limit]
