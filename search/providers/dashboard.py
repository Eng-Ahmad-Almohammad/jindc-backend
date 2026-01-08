"""Dashboard search provider."""

import re
from typing import Any, Dict, Optional

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector, TrigramSimilarity
from django.db import connection
from django.db.models import F, Q
from django.db.models.query import QuerySet

from superset_integration.models import Dashboard

from .base import BaseSearchProvider


class DashboardSearchProvider(BaseSearchProvider):
    """Dashboard search provider."""

    name: str = "dashboards"

    def search(
        self: "DashboardSearchProvider",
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

        return [self._serialize_dashboard(dashboard) for dashboard in qs]

    def _serialize_dashboard(
        self: "DashboardSearchProvider",
        dashboard: Dashboard,
    ) -> Dict[str, Any]:
        """Serialize a dashboard with entity information."""
        entity = getattr(dashboard, "entity", None)
        return {
            "id": dashboard.id,
            "type": "dashboard",
            "title_en": dashboard.name_en,
            "title_ar": dashboard.name_ar,
            "superset_dashboard_id": dashboard.superset_dashboard_id,
            "embed_uuid": dashboard.embed_uuid,
            "is_published": dashboard.is_published,
            "parent": self._serialize_entity(entity),
            "rank": getattr(
                dashboard, "total_rank", getattr(dashboard, "rank", None)
            ),  # postgres results
        }

    def _serialize_entity(
        self: "DashboardSearchProvider",
        entity: Optional[Any],
    ) -> Optional[Dict[str, Any]]:
        """Serialize the entity (ContentNode or other) that this dashboard belongs to."""
        if entity is None:
            return None

        # Check if it's a ContentNode (has type, name_en, name_ar, parent)
        if hasattr(entity, "type") and hasattr(entity, "name_en"):
            return {
                "id": entity.id,
                "type": entity.type,
                "title_en": entity.name_en,
                "title_ar": entity.name_ar,
                "description_en": getattr(entity, "description_en", None),
                "description_ar": getattr(entity, "description_ar", None),
                "parent": self._serialize_entity_parent(
                    getattr(entity, "parent", None),
                ),
            }

        # For other entity types (MainPage, Governorate, etc.)
        result = {
            "id": str(entity.id),
            "type": entity.__class__.__name__.lower(),
            "title_en": getattr(entity, "name_en", None),
            "title_ar": getattr(entity, "name_ar", None),
        }

        # Add code field for Governorate entities
        if entity.__class__.__name__ == "Governorate" and hasattr(entity, "code"):
            result["code"] = entity.code

        return result

    def _serialize_entity_parent(
        self: "DashboardSearchProvider",
        node: Optional[Any],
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
            "parent": self._serialize_entity_parent(node.parent),
        }

    # -------------------------------------------------------
    # PostgreSQL Full-Text Search
    # -------------------------------------------------------
    def _search_postgres(
        self: "DashboardSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[Dashboard]:
        """Search dashboards using PostgreSQL full-text search."""
        sanitized = re.sub(r"[!&|:<']", "", query)
        if not sanitized.strip():
            return Dashboard.objects.none()

        # Build raw tsquery with prefix search
        terms = sanitized.split()
        raw_query = " & ".join(f"{t}:*" for t in terms)

        search_query_en = SearchQuery(raw_query, config="english", search_type="raw")
        search_query_ar = SearchQuery(raw_query, config="arabic", search_type="raw")

        # Search in dashboard names
        search_vector_en = SearchVector(
            "name_en",
            weight="A",
            config="english",
        ) + SearchVector("name_ar", weight="A", config="english")
        search_vector_ar = SearchVector(
            "name_ar",
            weight="A",
            config="arabic",
        ) + SearchVector("name_en", weight="A", config="arabic")

        # Note: For GenericForeignKey (entity), we can't directly search in related fields
        # We'll search dashboard names primarily, and entity search would require
        # more complex queries or denormalization

        # Build QuerySet with Combined Scoring
        # TrigramSimilarity catches partial/fuzzy matches like "طقس22" when searching "طقس"
        qs = Dashboard.objects.annotate(
            search_en=search_vector_en,
            search_ar=search_vector_ar,
            rank_en=SearchRank(search_vector_en, search_query_en),
            rank_ar=SearchRank(search_vector_ar, search_query_ar),
            # Similarity score (0 to 1) for partial/fuzzy matching
            similarity_ar=TrigramSimilarity("name_ar", query),
            similarity_en=TrigramSimilarity("name_en", query),
        ).annotate(
            # Total rank: combine linguistic relevance and character similarity
            # Weight FTS higher (x2) than similarity for better relevance
            total_rank=(
                F("rank_en") * 2
                + F("rank_ar") * 2
                + F("similarity_ar")
                + F("similarity_en")
            ),
        )

        # Build filter: FTS + Trigram only (no icontains for performance - large dataset)
        qs = qs.filter(
            Q(search_en=search_query_en)
            | Q(search_ar=search_query_ar)
            | Q(similarity_ar__gt=0.15)  # Lower threshold for better partial matching
            | Q(similarity_en__gt=0.15),  # Lower threshold for better partial matching
        )

        if "is_published" in filters:
            is_published = filters["is_published"]
            if isinstance(is_published, str):
                is_published = is_published.lower() == "true"
            qs = qs.filter(is_published=is_published)

        # Note: GenericForeignKey (entity) cannot use select_related/prefetch_related
        # Entity will be fetched when accessed in _serialize_dashboard
        qs = qs.select_related("content_type")

        return qs.order_by("-total_rank")[:limit]

    # -------------------------------------------------------
    # SQLite Fallback Search
    # -------------------------------------------------------
    def _search_sqlite(
        self: "DashboardSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[Dashboard]:
        """Fallback for SQLite: simple icontains search."""
        filter_q = Q(name_en__icontains=query)
        filter_q |= Q(name_ar__icontains=query)
        qs = Dashboard.objects.filter(filter_q)

        if "is_published" in filters:
            is_published = filters["is_published"]
            if isinstance(is_published, str):
                is_published = is_published.lower() == "true"
            qs = qs.filter(is_published=is_published)

        # Note: GenericForeignKey (entity) cannot use select_related/prefetch_related
        # Entity will be fetched when accessed in _serialize_dashboard
        qs = qs.select_related("content_type")

        return qs.order_by("-updated_at")[:limit]
