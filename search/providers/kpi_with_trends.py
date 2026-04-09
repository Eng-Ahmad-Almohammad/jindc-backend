"""KPI With Trends search provider."""

import logging
import re
from typing import Any, Dict, Optional

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector, TrigramWordSimilarity
from django.db import connection
from django.db.models import F, FloatField, Q
from django.db.models.functions import Coalesce
from django.db.models.query import QuerySet

from kpi.models import KPIWithTrends, KPIWithTrendsPlacement
from workflow.models import WorkflowExecutionStatusChoices, WorkflowInstance
from workflow.utils import get_latest_published_versions

from ..utils import get_descendant_node_ids
from .base import BaseSearchProvider

logger = logging.getLogger(__name__)


class KPIWithTrendsSearchProvider(BaseSearchProvider):
    """KPI With Trends search provider."""

    name: str = "kpi_with_trends"

    @staticmethod
    def _apply_is_published_filter(
        qs: QuerySet[KPIWithTrends],
        value: bool,
    ) -> QuerySet[KPIWithTrends]:
        """Apply published/unpublished filter using workflow state."""
        if value:
            return get_latest_published_versions(KPIWithTrends, qs)

        content_type = ContentType.objects.get_for_model(KPIWithTrends)
        published_ids = WorkflowInstance.objects.filter(
            content_type=content_type,
            status=WorkflowExecutionStatusChoices.COMPLETED,
        ).values_list("object_id", flat=True)
        return qs.exclude(id__in=published_ids)

    def search(
        self: "KPIWithTrendsSearchProvider",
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

        results = [self._serialize_kpi_with_trends(kpi) for kpi in qs]

        if engine == "postgresql" and getattr(
            settings,
            "SEARCH_SEMANTIC_ENABLED",
            False,
        ):
            from search.semantic import blend_with_semantic

            results = blend_with_semantic(
                provider_name=self.name,
                query=query,
                lexical_results=results,
                fetch_by_ids=lambda ids, **kw: self._fetch_for_semantic_blend(
                    ids,
                    **kw,
                ),
                limit=limit,
                **filters,
            )

        return results

    def _fetch_for_semantic_blend(
        self: "KPIWithTrendsSearchProvider",
        ids: list[str],
        **filters: dict,
    ) -> list[dict]:
        """Fetch and serialize KPIWithTrends by IDs, applying publish and category guards."""
        qs = KPIWithTrends.objects.filter(id__in=ids)
        val = filters.get("is_published", True)
        is_published = val.lower() == "true" if isinstance(val, str) else bool(val)
        qs = self._apply_is_published_filter(qs, is_published)
        qs = self._apply_category_filter(qs, filters)
        return [self._serialize_kpi_with_trends(k) for k in qs]

    def _apply_category_filter(
        self: "KPIWithTrendsSearchProvider",
        qs: QuerySet[KPIWithTrends],
        filters: dict,
    ) -> QuerySet[KPIWithTrends]:
        """Filter KPIWithTrends by category (topic/section) placement."""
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

        kpi_ids = KPIWithTrendsPlacement.objects.filter(
            topic_id__in=all_node_ids,
        ).values_list("kpi_with_trends_id", flat=True)

        if not kpi_ids:
            return qs.none()

        return qs.filter(id__in=kpi_ids)

    def _serialize_kpi_with_trends(
        self: "KPIWithTrendsSearchProvider",
        kpi: KPIWithTrends,
    ) -> Dict[str, Any]:
        """Serialize a KPI With Trends with placement and topic information."""
        placement = kpi.placements.first()
        parent = None
        topic = None

        if placement:
            parent = self._serialize_entity(placement.place)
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
            "rank": getattr(kpi, "total_rank", 0.0),
        }

    def _serialize_entity(
        self: "KPIWithTrendsSearchProvider",
        entity: Optional[Any],
    ) -> Optional[Dict[str, Any]]:
        """Serialize the entity (Governorate, MainPage) that this KPI belongs to."""
        if entity is None:
            return None

        if entity.__class__.__name__ == "Governorate":
            return {
                "id": str(entity.id),
                "type": "governorate",
                "title_en": entity.name_en,
                "title_ar": entity.name_ar,
                "description_en": getattr(entity, "description_en", None),
                "description_ar": getattr(entity, "description_ar", None),
                "code": getattr(entity, "code", None),
                "parent": self._serialize_region(getattr(entity, "region", None)),
            }

        if entity.__class__.__name__ == "MainPage":
            return {
                "id": str(entity.id),
                "type": "mainpage",
                "title_en": "Main Page",
                "title_ar": "الصفحة الرئيسية",
                "parent": None,
            }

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
            "type": topic.type,
            "title_en": topic.name_en,
            "title_ar": topic.name_ar,
            "description_en": topic.description_en,
            "description_ar": topic.description_ar,
            "parent": None,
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
        sanitized = re.sub(r"[!&|:<']", "", query).strip()
        if not sanitized:
            return KPIWithTrends.objects.none()

        # 1. FTS Query - use prefix search for words > 3 chars
        terms = sanitized.split()
        raw_query = " & ".join(f"{t}:*" if len(t) > 3 else t for t in terms)

        search_query_en = SearchQuery(raw_query, config="english", search_type="raw")
        search_query_ar = SearchQuery(raw_query, config="arabic", search_type="raw")

        search_vector_en = (
            SearchVector("name_en", weight="A", config="english")
            + SearchVector("description_en", weight="B", config="english")
            + SearchVector("source_en", weight="B", config="english")
        )
        search_vector_ar = (
            SearchVector("name_ar", weight="A", config="arabic")
            + SearchVector("description_ar", weight="B", config="arabic")
            + SearchVector("source_ar", weight="B", config="arabic")
        )

        # 2. Annotation with Coalesce to prevent NULL issues
        qs = KPIWithTrends.objects.annotate(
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
                TrigramWordSimilarity(query, "name_ar"),
                0.0,
                output_field=FloatField(),
            ),
            word_sim_en=Coalesce(
                TrigramWordSimilarity(query, "name_en"),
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

        # 3. Filtering - higher threshold to filter out prefix-only matches
        similarity_threshold = 0.6

        qs = qs.filter(
            Q(rank_ar__gt=0.1)
            | Q(rank_en__gt=0.1)
            | Q(word_sim_ar__gt=similarity_threshold)
            | Q(word_sim_en__gt=similarity_threshold)  # noqa: C812
        )

        val = filters.get("is_published", True)
        is_published = val.lower() == "true" if isinstance(val, str) else bool(val)
        qs = self._apply_is_published_filter(qs, is_published)

        qs = self._apply_category_filter(qs, filters)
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
        qs = KPIWithTrends.objects.filter(
            Q(name_en__icontains=query)
            | Q(name_ar__icontains=query)
            | Q(description_en__icontains=query)
            | Q(description_ar__icontains=query)
            | Q(source_en__icontains=query)
            | Q(source_ar__icontains=query)  # noqa: C812
        )

        val = filters.get("is_published", True)
        is_published = val.lower() == "true" if isinstance(val, str) else bool(val)
        qs = self._apply_is_published_filter(qs, is_published)

        qs = self._apply_category_filter(qs, filters)
        return qs.order_by("-updated_at")[:limit]

    # -------------------------------------------------------
    # Suggestions (Lightweight Autocomplete)
    # -------------------------------------------------------
    def suggest(
        self: "KPIWithTrendsSearchProvider",
        query: str,
        limit: int = 5,
    ) -> list[dict]:
        """Return lightweight suggestions for autocomplete."""
        if not query or len(query) < 2:
            return []

        qs = KPIWithTrends.objects.filter(
            Q(name_en__icontains=query) | Q(name_ar__icontains=query)  # noqa: C812
        ).only("id", "name_en", "name_ar")
        qs = self._apply_is_published_filter(qs, True)[:limit]

        return [
            {
                "id": str(kpi.id),
                "type": "kpi_with_trends",
                "title_en": kpi.name_en,
                "title_ar": kpi.name_ar,
            }
            for kpi in qs
        ]
