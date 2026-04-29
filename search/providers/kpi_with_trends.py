"""KPI With Trends search provider."""

from typing import Any, Dict, Optional

from django.contrib.contenttypes.models import ContentType
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector, TrigramWordSimilarity
from django.db import connection
from django.db.models import F, FloatField, Prefetch, Q
from django.db.models.functions import Coalesce
from django.db.models.query import QuerySet

from kpi.models import KPIWithTrends, KPIWithTrendsPlacement
from workflow.models import WorkflowExecutionStatusChoices, WorkflowInstance
from workflow.utils import get_latest_published_versions

from ..utils import (
    build_language_queries,
    contains_arabic,
    get_descendant_node_ids,
    is_short_arabic_query,
    sanitize_search_text,
)
from .base import BaseSearchProvider


class KPIWithTrendsSearchProvider(BaseSearchProvider):
    """KPI With Trends search provider."""

    name: str = "kpi_with_trends"

    @staticmethod
    def _get_category_scope_ids(filters: dict) -> set[str] | None:
        """Resolve category IDs plus descendants from request filters."""
        if "categories" not in filters:
            return None

        category_ids = [
            cat_id.strip()
            for cat_id in filters["categories"].split(",")
            if cat_id.strip()
        ]
        if not category_ids:
            return None

        descendant_ids = get_descendant_node_ids(category_ids)
        return set(category_ids) | descendant_ids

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

        return [self._serialize_kpi_with_trends(kpi) for kpi in qs]

    def _apply_category_filter(
        self: "KPIWithTrendsSearchProvider",
        qs: QuerySet[KPIWithTrends],
        filters: dict,
    ) -> QuerySet[KPIWithTrends]:
        """Filter KPIWithTrends by category (topic/section) placement."""
        all_node_ids = self._get_category_scope_ids(filters)
        if all_node_ids is None:
            return qs

        return qs.filter(placements__topic_id__in=all_node_ids).distinct()

    def _serialize_kpi_with_trends(
        self: "KPIWithTrendsSearchProvider",
        kpi: KPIWithTrends,
    ) -> Dict[str, Any]:
        """Serialize a KPI With Trends with placement and topic information."""
        placement = None
        matched_placements = getattr(kpi, "matched_placements", None)
        if matched_placements:
            placement = matched_placements[0]
        elif hasattr(kpi, "_prefetched_objects_cache") and "placements" in getattr(
            kpi,
            "_prefetched_objects_cache",
            {},
        ):
            placements = kpi._prefetched_objects_cache.get("placements", [])
            placement = placements[0] if placements else None
        else:
            placement = kpi.placements.select_related("topic").first()
        parent = None
        topic = None

        if placement:
            if placement.topic:
                topic = self._serialize_topic(placement.topic)
                # When a KPI is associated with a topic/section, expose that as the
                # primary parent context for search results.
                parent = topic
            else:
                parent = self._serialize_entity(placement.place)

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
        query_en, query_ar, raw_query_en, raw_query_ar = build_language_queries(query)
        if not query_en and not query_ar:
            return KPIWithTrends.objects.none()

        # 1. FTS Query - use language-specific normalization and prefix rules
        search_query_en = SearchQuery(raw_query_en, config="english", search_type="raw")
        search_query_ar = SearchQuery(raw_query_ar, config="arabic", search_type="raw")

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

        # 3. Filtering - Arabic uses lower trigram threshold due to orthographic variance.
        similarity_threshold_en = 0.6
        if is_short_arabic_query(query):
            similarity_threshold_ar = 0.75
        else:
            similarity_threshold_ar = 0.35 if contains_arabic(query) else 0.6

        filter_q = (
            Q(rank_ar__gt=0.1)
            | Q(rank_en__gt=0.1)
            | Q(word_sim_ar__gt=similarity_threshold_ar)
            | Q(word_sim_en__gt=similarity_threshold_en)  # noqa: C812
        )
        if contains_arabic(query):
            fallback_query_ar = sanitize_search_text(query)
            fallback_q = (
                Q(name_ar__icontains=fallback_query_ar)
                | Q(description_ar__icontains=fallback_query_ar)
                | Q(source_ar__icontains=fallback_query_ar)
            )
            tokens = [token for token in fallback_query_ar.split() if len(token) >= 2]
            token_q = Q()
            for token in tokens:
                token_q &= (
                    Q(name_ar__icontains=token)
                    | Q(description_ar__icontains=token)
                    | Q(source_ar__icontains=token)
                )
            if tokens:
                fallback_q |= token_q
            filter_q |= fallback_q
        qs = qs.filter(filter_q)
        val = filters.get("is_published", True)
        is_published = val.lower() == "true" if isinstance(val, str) else bool(val)
        qs = self._apply_is_published_filter(qs, is_published)

        category_scope_ids = self._get_category_scope_ids(filters)
        qs = self._apply_category_filter(qs, filters)
        if category_scope_ids is not None:
            qs = qs.prefetch_related(
                Prefetch(
                    "placements",
                    queryset=KPIWithTrendsPlacement.objects.filter(
                        topic_id__in=category_scope_ids,
                    ).select_related("topic"),
                    to_attr="matched_placements",
                ),
            )
        else:
            qs = qs.prefetch_related(
                Prefetch(
                    "placements",
                    queryset=KPIWithTrendsPlacement.objects.select_related("topic"),
                ),
            )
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

        category_scope_ids = self._get_category_scope_ids(filters)
        qs = self._apply_category_filter(qs, filters)
        if category_scope_ids is not None:
            qs = qs.prefetch_related(
                Prefetch(
                    "placements",
                    queryset=KPIWithTrendsPlacement.objects.filter(
                        topic_id__in=category_scope_ids,
                    ).select_related("topic"),
                    to_attr="matched_placements",
                ),
            )
        else:
            qs = qs.prefetch_related(
                Prefetch(
                    "placements",
                    queryset=KPIWithTrendsPlacement.objects.select_related("topic"),
                ),
            )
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
