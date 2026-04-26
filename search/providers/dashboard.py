"""Dashboard search provider."""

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

from content.models import ContentNode
from superset_integration.models import Dashboard
from workflow.models import WorkflowExecutionStatusChoices, WorkflowInstance
from workflow.utils import get_latest_published_versions

from ..utils import get_descendant_node_ids
from .base import BaseSearchProvider

logger = logging.getLogger(__name__)


class DashboardSearchProvider(BaseSearchProvider):
    """Dashboard search provider."""

    name: str = "dashboards"

    @staticmethod
    def _apply_is_published_filter(
        qs: QuerySet[Dashboard],
        value: bool,
    ) -> QuerySet[Dashboard]:
        """Apply published/unpublished filter using workflow state."""
        if value:
            return get_latest_published_versions(Dashboard, qs)

        content_type = ContentType.objects.get_for_model(Dashboard)
        published_ids = WorkflowInstance.objects.filter(
            content_type=content_type,
            status=WorkflowExecutionStatusChoices.COMPLETED,
        ).values_list("object_id", flat=True)
        return qs.exclude(id__in=published_ids)

    def search(
        self: "DashboardSearchProvider",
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

        results = [self._serialize_dashboard(dashboard) for dashboard in qs]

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
        self: "DashboardSearchProvider",
        ids: list[str],
        **filters: dict,
    ) -> list[dict]:
        """Fetch and serialize Dashboards by IDs, applying publish and category guards."""
        qs = Dashboard.objects.filter(id__in=ids, shared_with_users__isnull=True)
        val = filters.get("is_published", True)
        is_published = val.lower() == "true" if isinstance(val, str) else bool(val)
        qs = self._apply_is_published_filter(qs, is_published)
        qs = self._apply_category_filter(qs, filters)
        qs = qs.select_related("content_type").prefetch_related("provider_configs")
        return [self._serialize_dashboard(d) for d in qs]

    def _apply_category_filter(
        self: "DashboardSearchProvider",
        qs: QuerySet[Dashboard],
        filters: dict,
    ) -> QuerySet[Dashboard]:
        """Filter Dashboards by category (ContentNode and descendants)."""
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

        contentnode_ct = ContentType.objects.get_for_model(ContentNode)
        return qs.filter(content_type=contentnode_ct, object_id__in=all_node_ids)

    def _serialize_dashboard(
        self: "DashboardSearchProvider",
        dashboard: Dashboard,
    ) -> Dict[str, Any]:
        """Serialize a dashboard with entity information and provider configs."""
        entity = getattr(dashboard, "entity", None)
        configs = list(
            dashboard.provider_configs.filter(is_active=True).values(
                "id",
                "provider",
                "language",
                "embed_type",
                "external_id",
                "embed_payload",
            ),
        )
        return {
            "id": dashboard.id,
            "type": "dashboard",
            "title_en": dashboard.name_en,
            "title_ar": dashboard.name_ar,
            "providers": configs,
            "is_published": dashboard.is_published,
            "parent": self._serialize_entity(entity),
            "rank": getattr(dashboard, "total_rank", 0.0),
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
        sanitized = re.sub(r"[!&|:<']", "", query).strip()
        if not sanitized:
            return Dashboard.objects.none()

        # 1. FTS Query - use prefix search for words > 3 chars
        terms = sanitized.split()
        raw_query = " & ".join(f"{t}:*" if len(t) > 3 else t for t in terms)

        search_query_en = SearchQuery(raw_query, config="english", search_type="raw")
        search_query_ar = SearchQuery(raw_query, config="arabic", search_type="raw")

        search_vector_en = SearchVector("name_en", weight="A", config="english")
        search_vector_ar = SearchVector("name_ar", weight="A", config="arabic")

        # 2. Annotation with Coalesce to prevent NULL issues
        qs = Dashboard.objects.annotate(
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
        qs = qs.filter(shared_with_users__isnull=True)

        val = filters.get("is_published", True)
        is_published = val.lower() == "true" if isinstance(val, str) else bool(val)
        qs = self._apply_is_published_filter(qs, is_published)

        qs = self._apply_category_filter(qs, filters)
        qs = qs.select_related("content_type").prefetch_related("provider_configs")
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
        qs = Dashboard.objects.filter(
            Q(name_en__icontains=query) | Q(name_ar__icontains=query)  # noqa: C812
        )
        qs = qs.filter(shared_with_users__isnull=True)

        val = filters.get("is_published", True)
        is_published = val.lower() == "true" if isinstance(val, str) else bool(val)
        qs = self._apply_is_published_filter(qs, is_published)

        qs = self._apply_category_filter(qs, filters)
        qs = qs.select_related("content_type").prefetch_related("provider_configs")
        return qs.order_by("-updated_at")[:limit]

    # -------------------------------------------------------
    # Suggestions (Lightweight Autocomplete)
    # -------------------------------------------------------
    def suggest(
        self: "DashboardSearchProvider",
        query: str,
        limit: int = 5,
    ) -> list[dict]:
        """Return lightweight suggestions for autocomplete."""
        if not query or len(query) < 2:
            return []

        qs = Dashboard.objects.filter(
            Q(name_en__icontains=query) | Q(name_ar__icontains=query)  # noqa: C812
        ).only("id", "name_en", "name_ar")
        qs = qs.filter(shared_with_users__isnull=True)
        qs = self._apply_is_published_filter(qs, True)[:limit]

        return [
            {
                "id": str(dashboard.id),
                "type": "dashboard",
                "title_en": dashboard.name_en,
                "title_ar": dashboard.name_ar,
            }
            for dashboard in qs
        ]
