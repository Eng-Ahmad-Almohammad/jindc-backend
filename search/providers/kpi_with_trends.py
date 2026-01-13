"""KPI With Trends search provider."""

import re
from typing import Any, Dict, Optional

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector, TrigramSimilarity
from django.db import connection
from django.db.models import F, Q
from django.db.models.query import QuerySet

from kpi.models import KPIWithTrends

from .base import BaseSearchProvider


class KPIWithTrendsSearchProvider(BaseSearchProvider):
    """KPI With Trends search provider."""

    name: str = "kpi_with_trends"

    def search(
        self: "KPIWithTrendsSearchProvider",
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

        return [self._serialize_kpi_with_trends(kpi) for kpi in qs]

    def _serialize_kpi_with_trends(
        self: "KPIWithTrendsSearchProvider",
        kpi: KPIWithTrends,
    ) -> Dict[str, Any]:
        """Serialize a KPI With Trends with placement and topic information."""
        # Get first placement for context (if any)
        placement = kpi.placements.first()
        parent = None
        topic = None

        if placement:
            # Serialize place (MainPage or Governorate)
            parent = self._serialize_entity(placement.place)
            # Serialize topic
            if placement.topic:
                topic = self._serialize_topic(placement.topic)

        return {
            "id": str(kpi.id),
            "type": "kpi_with_trends",
            "name_en": kpi.name_en,
            "name_ar": kpi.name_ar,
            "description_en": kpi.description_en,
            "description_ar": kpi.description_ar,
            "source_en": kpi.source_en,
            "source_ar": kpi.source_ar,
            "icon": kpi.icon,
            "x_axis_label_en": kpi.x_axis_label_en,
            "x_axis_label_ar": kpi.x_axis_label_ar,
            "y_axis_label_en": kpi.y_axis_label_en,
            "y_axis_label_ar": kpi.y_axis_label_ar,
            "positive_change_color": kpi.positive_change_color,
            "negative_change_color": kpi.negative_change_color,
            "cached_value": kpi.cached_value,
            "cached_year": kpi.cached_year,
            "cached_trend_points": kpi.cached_trend_points,
            "cached_trend_color": kpi.cached_trend_color,
            "unit_en": kpi.unit_en,
            "unit_ar": kpi.unit_ar,
            "parent": parent,
            "topic": topic,
            "rank": getattr(
                kpi,
                "total_rank",
                getattr(kpi, "rank", None),
            ),  # postgres results
        }

    def _serialize_entity(
        self: "KPIWithTrendsSearchProvider",
        entity: Optional[Any],
    ) -> Optional[Dict[str, Any]]:
        """Serialize the entity (Governorate, MainPage) that this KPI belongs to."""
        if entity is None:
            return None

        # For Governorate
        if entity.__class__.__name__ == "Governorate":
            return {
                "id": str(entity.id),
                "type": "governorate",
                "title_en": entity.name_en,
                "title_ar": entity.name_ar,
                "description_en": getattr(entity, "description_en", None),
                "description_ar": getattr(entity, "description_ar", None),
                "code": getattr(entity, "code", None),
                "parent": self._serialize_region(
                    getattr(entity, "region", None),
                ),
            }

        # For MainPage
        if entity.__class__.__name__ == "MainPage":
            return {
                "id": str(entity.id),
                "type": "mainpage",
                "title_en": "Main Page",
                "title_ar": "الصفحة الرئيسية",
                "parent": None,
            }

        # Fallback for other entity types
        return {
            "id": str(entity.id),
            "type": entity.__class__.__name__.lower(),
            "title_en": getattr(entity, "name_en", None),
            "title_ar": getattr(entity, "name_ar", None),
        }

    def _serialize_topic(
        self: "KPIWithTrendsSearchProvider",
        topic: Any,
    ) -> Dict[str, Any]:
        """Serialize topic or section."""
        return {
            "id": str(topic.id),
            "type": topic.type,  # "topic" or "section"
            "title_en": topic.name_en,
            "title_ar": topic.name_ar,
            "description_en": topic.description_en,
            "description_ar": topic.description_ar,
            "parent": None,  # Topics and sections don't have parents in this context
        }

    def _serialize_region(
        self: "KPIWithTrendsSearchProvider",
        region: Optional[Any],
    ) -> Optional[Dict[str, Any]]:
        """Serialize region."""
        if region is None:
            return None
        return {
            "id": str(region.id),
            "type": "region",
            "title_en": region.name_en,
            "title_ar": region.name_ar,
            "description_en": getattr(region, "description_en", None),
            "description_ar": getattr(region, "description_ar", None),
            "parent": None,
        }

    # -------------------------------------------------------
    # PostgreSQL Full-Text Search
    # -------------------------------------------------------
    def _search_postgres(
        self: "KPIWithTrendsSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[KPIWithTrends]:
        """Search KPI With Trends using PostgreSQL full-text search."""
        sanitized = re.sub(r"[!&|:<']", "", query)
        if not sanitized.strip():
            return KPIWithTrends.objects.none()

        # Build raw tsquery with prefix search
        terms = sanitized.split()
        raw_query = " & ".join(f"{t}:*" for t in terms)

        search_query_en = SearchQuery(raw_query, config="english", search_type="raw")
        search_query_ar = SearchQuery(raw_query, config="arabic", search_type="raw")

        # Search in KPI names, descriptions, and sources (NOT unit fields)
        search_vector_en = (
            SearchVector(
                "name_en",
                weight="A",
                config="english",
            )
            + SearchVector("description_en", weight="B", config="english")
            + SearchVector("source_en", weight="B", config="english")
        )
        search_vector_ar = (
            SearchVector(
                "name_ar",
                weight="A",
                config="arabic",
            )
            + SearchVector("description_ar", weight="B", config="arabic")
            + SearchVector("source_ar", weight="B", config="arabic")
        )

        # Build QuerySet with Combined Scoring
        # TrigramSimilarity catches partial/fuzzy matches like "طقس22" when searching "طقس"
        qs = KPIWithTrends.objects.annotate(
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
            | Q(similarity_en__gt=0.15)  # noqa: C812
        )

        # Note: GenericForeignKey (placements) cannot use select_related/prefetch_related
        # Placements will be fetched when accessed in _serialize_kpi_with_trends

        return qs.order_by("-total_rank")[:limit]

    # -------------------------------------------------------
    # SQLite Fallback Search
    # -------------------------------------------------------
    def _search_sqlite(
        self: "KPIWithTrendsSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[KPIWithTrends]:
        """Fallback for SQLite: simple icontains search."""
        filter_q = Q(name_en__icontains=query)
        filter_q |= Q(name_ar__icontains=query)
        filter_q |= Q(description_en__icontains=query)
        filter_q |= Q(description_ar__icontains=query)
        filter_q |= Q(source_en__icontains=query)
        filter_q |= Q(source_ar__icontains=query)
        qs = KPIWithTrends.objects.filter(filter_q)

        return qs.order_by("-updated_at")[:limit]
