"""Dataset search provider."""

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

from search.utils import get_all_folder_ids_under_nodes
from superset_integration.models import Dataset
from workflow.models import WorkflowExecutionStatusChoices, WorkflowInstance
from workflow.utils import get_latest_published_versions

from .base import BaseSearchProvider

logger = logging.getLogger(__name__)


class DatasetSearchProvider(BaseSearchProvider):
    """Dataset search provider."""

    name: str = "datasets"

    @staticmethod
    def _apply_is_published_filter(
        qs: QuerySet[Dataset],
        value: bool,
    ) -> QuerySet[Dataset]:
        """Apply published/unpublished filter using workflow state."""
        if value:
            return get_latest_published_versions(Dataset, qs)

        content_type = ContentType.objects.get_for_model(Dataset)
        published_ids = WorkflowInstance.objects.filter(
            content_type=content_type,
            status=WorkflowExecutionStatusChoices.COMPLETED,
        ).values_list("object_id", flat=True)
        return qs.exclude(id__in=published_ids)

    def search(
        self: "DatasetSearchProvider",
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

        results = [self._serialize_dataset(dataset) for dataset in qs]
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
        self: "DatasetSearchProvider",
        ids: list[str],
        **filters: dict,
    ) -> list[dict]:
        """Fetch and serialize Datasets by IDs, applying publish and category guards."""
        qs = Dataset.objects.filter(id__in=ids, node__isnull=False)
        val = filters.get("is_published", True)
        is_published = val.lower() == "true" if isinstance(val, str) else bool(val)
        qs = self._apply_is_published_filter(qs, is_published)
        qs = self._apply_category_filter(qs, filters)
        qs = qs.select_related("node", "node__parent")
        return [self._serialize_dataset(ds) for ds in qs]

    def _apply_category_filter(
        self: "DatasetSearchProvider",
        qs: QuerySet[Dataset],
        filters: dict,
    ) -> QuerySet[Dataset]:
        """Filter Datasets by category (folders under topics/sections)."""
        if "categories" not in filters:
            return qs

        category_ids = [
            cat_id.strip()
            for cat_id in filters["categories"].split(",")
            if cat_id.strip()
        ]
        if not category_ids:
            return qs

        # Get all folder IDs under the categories (datasets are linked to folders)
        folder_ids = get_all_folder_ids_under_nodes(category_ids)

        # Also check if any category itself is a folder
        from content.models import ContentNode

        category_folder_ids = ContentNode.objects.filter(
            id__in=category_ids,
            type="folder",
        ).values_list("id", flat=True)

        all_folder_ids = folder_ids | set(category_folder_ids)

        if not all_folder_ids:
            return qs.none()

        return qs.filter(node_id__in=all_folder_ids)

    def _serialize_dataset(
        self: "DatasetSearchProvider",
        dataset: Dataset,
    ) -> Dict[str, Any]:
        """Serialize a dataset with node hierarchy."""
        node = getattr(dataset, "node", None)
        return {
            "id": dataset.id,
            "type": "dataset",
            "title_en": dataset.name_en,
            "title_ar": dataset.name_ar,
            "superset_dataset_id": dataset.superset_dataset_id,
            "is_published": dataset.is_published,
            "parent": self._serialize_parent(node),
            "rank": getattr(dataset, "total_rank", 0.0),
        }

    def _serialize_parent(
        self: "DatasetSearchProvider",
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
            "parent": self._serialize_parent(node.parent),
        }

    # -------------------------------------------------------
    # PostgreSQL Full-Text Search
    # -------------------------------------------------------
    def _search_postgres(
        self: "DatasetSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[Dataset]:
        sanitized = re.sub(r"[!&|:<']", "", query).strip()
        if not sanitized:
            return Dataset.objects.none()

        # 1. FTS Query - use prefix search for words > 3 chars
        terms = sanitized.split()
        raw_query = " & ".join(f"{t}:*" if len(t) > 3 else t for t in terms)

        search_query_en = SearchQuery(raw_query, config="english", search_type="raw")
        search_query_ar = SearchQuery(raw_query, config="arabic", search_type="raw")

        vector_en = (
            SearchVector("name_en", weight="A", config="english")
            + SearchVector("node__name_en", weight="B", config="english")
            + SearchVector("node__parent__name_en", weight="C", config="english")
        )
        vector_ar = (
            SearchVector("name_ar", weight="A", config="arabic")
            + SearchVector("node__name_ar", weight="B", config="arabic")
            + SearchVector("node__parent__name_ar", weight="C", config="arabic")
        )

        # JSON Path for labels search
        escaped_query = re.escape(query)
        json_path = f'$[*].label ? (@ like_regex "{escaped_query}" flag "i")'

        # Get datasets that match the JSONB path query (selected_columns labels)
        jsonb_matching_pks = list(
            Dataset.objects.extra(
                where=["selected_columns @? %s::jsonpath"],
                params=[json_path],
            ).values_list("pk", flat=True),
        )

        # 2. Annotation with Coalesce to prevent NULL issues
        qs = (
            Dataset.objects.filter(node__isnull=False)
            .annotate(
                rank_en=Coalesce(
                    SearchRank(vector_en, search_query_en),
                    0.0,
                    output_field=FloatField(),
                ),
                rank_ar=Coalesce(
                    SearchRank(vector_ar, search_query_ar),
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
            )
            .annotate(
                total_rank=(
                    (F("rank_en") + F("rank_ar"))
                    * 10.0  # Linguistic matches are top priority
                    + (F("word_sim_ar") + F("word_sim_en"))
                    * 3.0  # Word similarity is secondary
                ),
            )
        )

        # 3. Filtering - higher threshold to filter out prefix-only matches
        similarity_threshold = 0.6

        filter_q = (
            Q(rank_ar__gt=0.1)
            | Q(rank_en__gt=0.1)
            | Q(word_sim_ar__gt=similarity_threshold)
            | Q(word_sim_en__gt=similarity_threshold)  # noqa: C812
        )

        # Add JSONB label match if there are any matches
        if jsonb_matching_pks:
            filter_q |= Q(pk__in=jsonb_matching_pks)

        qs = qs.filter(filter_q)

        val = filters.get("is_published", True)
        is_published = val.lower() == "true" if isinstance(val, str) else bool(val)
        qs = self._apply_is_published_filter(qs, is_published)

        qs = self._apply_category_filter(qs, filters)
        return qs.select_related("node", "node__parent").order_by("-total_rank")[:limit]

    # -------------------------------------------------------
    # SQLite Fallback Search
    # -------------------------------------------------------
    def _search_sqlite(
        self: "DatasetSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[Dataset]:
        """Fallback for SQLite: simple icontains search."""
        qs = Dataset.objects.filter(
            node__isnull=False,
        ).filter(
            Q(name_en__icontains=query)
            | Q(name_ar__icontains=query)
            | Q(node__name_en__icontains=query)
            | Q(node__name_ar__icontains=query)
            | Q(node__parent__name_en__icontains=query)
            | Q(node__parent__name_ar__icontains=query)
            | Q(selected_columns__icontains=query)  # noqa: C812
        )

        val = filters.get("is_published", True)
        is_published = val.lower() == "true" if isinstance(val, str) else bool(val)
        qs = self._apply_is_published_filter(qs, is_published)

        qs = self._apply_category_filter(qs, filters)
        return qs.select_related(
            "node",
            "node__parent",
            "node__parent__parent",
        ).order_by("-updated_at")[:limit]

    # -------------------------------------------------------
    # Suggestions (Lightweight Autocomplete)
    # -------------------------------------------------------
    def suggest(
        self: "DatasetSearchProvider",
        query: str,
        limit: int = 5,
    ) -> list[dict]:
        """Return lightweight suggestions for autocomplete."""
        if not query or len(query) < 2:
            return []

        # Simple prefix/contains match for speed
        qs = (
            Dataset.objects.filter(
                node__isnull=False,
            )
            .filter(
                Q(name_en__icontains=query) | Q(name_ar__icontains=query)  # noqa: C812
            )
            .only("id", "name_en", "name_ar")
        )
        qs = self._apply_is_published_filter(qs, True)[:limit]

        return [
            {
                "id": str(dataset.id),
                "type": "dataset",
                "title_en": dataset.name_en,
                "title_ar": dataset.name_ar,
            }
            for dataset in qs
        ]
