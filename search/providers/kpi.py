"""KPI search provider."""

from typing import Any, Dict, Optional

from django.contrib.contenttypes.models import ContentType
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector, TrigramWordSimilarity
from django.db import connection
from django.db.models import F, FloatField, Q
from django.db.models.functions import Coalesce
from django.db.models.query import QuerySet

from content.models import ContentNode
from kpi.models import KPI, KPIPlacement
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


class KPISearchProvider(BaseSearchProvider):
    """KPI search provider."""

    name: str = "kpis"

    @staticmethod
    def _apply_is_published_filter(
        qs: QuerySet[KPI],
        value: bool,
    ) -> QuerySet[KPI]:
        """Apply published/unpublished filter using workflow state."""
        if value:
            return get_latest_published_versions(KPI, qs)

        content_type = ContentType.objects.get_for_model(KPI)
        published_ids = WorkflowInstance.objects.filter(
            content_type=content_type,
            status=WorkflowExecutionStatusChoices.COMPLETED,
        ).values_list("object_id", flat=True)
        return qs.exclude(id__in=published_ids)

    def search(
        self: "KPISearchProvider",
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

        return [self._serialize_kpi(kpi) for kpi in qs]

    def _apply_category_filter(
        self: "KPISearchProvider",
        qs: QuerySet[KPI],
        filters: dict,
    ) -> QuerySet[KPI]:
        """Filter KPIs by category (topic/section) placement."""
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

        contentnode_ct = ContentType.objects.get_for_model(ContentNode)
        kpi_ids = KPIPlacement.objects.filter(
            content_type=contentnode_ct,
            object_id__in=all_node_ids,
        ).values_list("kpi_id", flat=True)

        if not kpi_ids:
            return qs.none()

        return qs.filter(id__in=kpi_ids)

    def _serialize_kpi(
        self: "KPISearchProvider",
        kpi: KPI,
    ) -> Dict[str, Any]:
        """Serialize a KPI with placement information."""
        # Get first placement for parent context (if any)
        placement = kpi.placements.first()
        parent = None
        if placement:
            parent = self._serialize_entity(placement.entity)

        return {
            "id": str(kpi.id),
            "type": "kpi",
            "title_en": kpi.name_en,
            "title_ar": kpi.name_ar,
            "description_en": kpi.description_en,
            "description_ar": kpi.description_ar,
            "icon": kpi.icon,
            "icon_color": kpi.icon_color,
            "positive_change_color": kpi.positive_change_color,
            "negative_change_color": kpi.negative_change_color,
            "current_value": kpi.current_value,
            "previous_value": kpi.previous_value,
            "unit_en": kpi.unit_en,
            "unit_ar": kpi.unit_ar,
            "parent": parent,
            "rank": getattr(
                kpi,
                "total_rank",
                getattr(kpi, "rank", None),
            ),  # postgres results
        }

    def _serialize_entity(
        self: "KPISearchProvider",
        entity: Optional[Any],
    ) -> Optional[Dict[str, Any]]:
        """Serialize the entity (ContentNode, Governorate, MainPage) that this KPI belongs to."""
        if entity is None:
            return None

        # Check if it's a ContentNode (has type, name_en, name_ar, parent)
        if hasattr(entity, "type") and hasattr(entity, "name_en"):
            return {
                "id": str(entity.id),
                "type": entity.type,
                "title_en": entity.name_en,
                "title_ar": entity.name_ar,
                "description_en": getattr(entity, "description_en", None),
                "description_ar": getattr(entity, "description_ar", None),
                "parent": self._serialize_entity_parent(
                    getattr(entity, "parent", None),
                ),
            }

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

    def _serialize_entity_parent(
        self: "KPISearchProvider",
        node: Optional[Any],
    ) -> Optional[Dict[str, Any]]:
        """Recursively serialize parent nodes."""
        if node is None:
            return None
        return {
            "id": str(node.id),
            "type": node.type,
            "title_en": node.name_en,
            "title_ar": node.name_ar,
            "description_en": node.description_en,
            "description_ar": node.description_ar,
            "parent": self._serialize_entity_parent(node.parent),
        }

    def _serialize_region(
        self: "KPISearchProvider",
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
        self: "KPISearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[KPI]:
        query_en, query_ar, raw_query_en, raw_query_ar = build_language_queries(query)
        if not query_en and not query_ar:
            return KPI.objects.none()

        # 1. FTS Query - use language-specific normalization and prefix rules
        search_query_en = SearchQuery(raw_query_en, config="english", search_type="raw")
        search_query_ar = SearchQuery(raw_query_ar, config="arabic", search_type="raw")

        search_vector_en = SearchVector(
            "name_en",
            weight="A",
            config="english",
        ) + SearchVector(
            "description_en",
            weight="B",
            config="english",
        )
        search_vector_ar = SearchVector(
            "name_ar",
            weight="A",
            config="arabic",
        ) + SearchVector(
            "description_ar",
            weight="B",
            config="arabic",
        )

        # 2. Annotation with Coalesce to prevent NULL issues in total_rank
        qs = KPI.objects.annotate(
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

        # 3. Filtering Strategy:
        # - TrigramWordSimilarity of 0.2857 = only prefix match (e.g., "ال" matching "الكرك")
        # - TrigramWordSimilarity of 0.5+ = actual word match
        # - Use 0.4 threshold to filter out prefix-only matches but catch real word matches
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
            fallback_q = Q(name_ar__icontains=fallback_query_ar) | Q(
                description_ar__icontains=fallback_query_ar,
            )
            tokens = [token for token in fallback_query_ar.split() if len(token) >= 2]
            token_q = Q()
            for token in tokens:
                token_q &= Q(name_ar__icontains=token) | Q(
                    description_ar__icontains=token,
                )
            if tokens:
                fallback_q |= token_q
            filter_q |= fallback_q
        qs = qs.filter(filter_q)

        val = filters.get("is_published", True)
        is_published = val.lower() == "true" if isinstance(val, str) else bool(val)
        qs = self._apply_is_published_filter(qs, is_published)

        qs = self._apply_category_filter(qs, filters)
        return qs.order_by("-total_rank", "name_ar").distinct()[:limit]

    # -------------------------------------------------------
    # SQLite Fallback Search
    # -------------------------------------------------------
    def _search_sqlite(
        self: "KPISearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[KPI]:
        """Fallback for SQLite: simple icontains search."""
        qs = KPI.objects.filter(
            Q(name_en__icontains=query)
            | Q(name_ar__icontains=query)
            | Q(description_en__icontains=query)
            | Q(description_ar__icontains=query)  # noqa: C812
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
        self: "KPISearchProvider",
        query: str,
        limit: int = 5,
    ) -> list[dict]:
        """Return lightweight suggestions for autocomplete."""
        if not query or len(query) < 2:
            return []

        # Simple prefix/contains match for speed
        qs = KPI.objects.filter(
            Q(name_en__icontains=query) | Q(name_ar__icontains=query)  # noqa: C812
        ).only("id", "name_en", "name_ar")
        qs = self._apply_is_published_filter(qs, True)[:limit]

        return [
            {
                "id": str(kpi.id),
                "type": "kpi",
                "title_en": kpi.name_en,
                "title_ar": kpi.name_ar,
            }
            for kpi in qs
        ]
