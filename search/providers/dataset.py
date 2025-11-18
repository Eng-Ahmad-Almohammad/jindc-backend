"""Dataset search provider."""

import re
from typing import Any, Dict, Optional

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db import connection
from django.db.models import F, Q
from django.db.models.query import QuerySet

from superset_integration.models import Dataset

from .base import BaseSearchProvider


class DatasetSearchProvider(BaseSearchProvider):
    """Dataset search provider."""

    name: str = "datasets"

    def search(
        self: "DatasetSearchProvider",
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

        return [self._serialize_dataset(dataset) for dataset in qs]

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
            "rank": getattr(dataset, "rank", None),  # only set for postgres results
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
        """Search datasets using PostgreSQL full-text search."""
        sanitized = re.sub(r"[!&|:<']", "", query)
        if not sanitized.strip():
            return Dataset.objects.none()

        # Build raw tsquery with prefix search
        terms = sanitized.split()
        raw_query = " & ".join(f"{t}:*" for t in terms)

        search_query_en = SearchQuery(raw_query, config="english", search_type="raw")
        search_query_ar = SearchQuery(raw_query, config="arabic", search_type="raw")

        # Search in dataset names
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

        # Search in parent node names (folder)
        search_vector_en += SearchVector(
            "node__name_en",
            weight="B",
            config="english",
        ) + SearchVector("node__name_ar", weight="B", config="english")
        search_vector_ar += SearchVector(
            "node__name_ar",
            weight="B",
            config="arabic",
        ) + SearchVector("node__name_en", weight="B", config="arabic")

        # Search in parent's parent names (section)
        search_vector_en += SearchVector(
            "node__parent__name_en",
            weight="C",
            config="english",
        ) + SearchVector("node__parent__name_ar", weight="C", config="english")
        search_vector_ar += SearchVector(
            "node__parent__name_ar",
            weight="C",
            config="arabic",
        ) + SearchVector("node__parent__name_en", weight="C", config="arabic")

        # Search in parent's parent's parent names (topic)
        search_vector_en += SearchVector(
            "node__parent__parent__name_en",
            weight="C",
            config="english",
        ) + SearchVector(
            "node__parent__parent__name_ar",
            weight="C",
            config="english",
        )
        search_vector_ar += SearchVector(
            "node__parent__parent__name_ar",
            weight="C",
            config="arabic",
        ) + SearchVector(
            "node__parent__parent__name_en",
            weight="C",
            config="arabic",
        )

        qs = Dataset.objects.annotate(
            search_en=search_vector_en,
            search_ar=search_vector_ar,
            rank_en=SearchRank(search_vector_en, search_query_en),
            rank_ar=SearchRank(search_vector_ar, search_query_ar),
            rank=F("rank_en") + F("rank_ar"),
        ).filter(Q(search_en=search_query_en) | Q(search_ar=search_query_ar))

        if "is_published" in filters:
            is_published = filters["is_published"]
            if isinstance(is_published, str):
                is_published = is_published.lower() == "true"
            qs = qs.filter(is_published=is_published)

        qs = qs.select_related(
            "node",
            "node__parent",
            "node__parent__parent",
        )
        return qs.order_by("-rank")[:limit]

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
        filter_q = Q(name_en__icontains=query)
        filter_q |= Q(name_ar__icontains=query)
        filter_q |= Q(node__name_en__icontains=query)
        filter_q |= Q(node__name_ar__icontains=query)
        filter_q |= Q(node__parent__name_en__icontains=query)
        filter_q |= Q(node__parent__name_ar__icontains=query)
        filter_q |= Q(node__parent__parent__name_en__icontains=query)
        filter_q |= Q(node__parent__parent__name_ar__icontains=query)
        qs = Dataset.objects.filter(filter_q)

        if "is_published" in filters:
            is_published = filters["is_published"]
            if isinstance(is_published, str):
                is_published = is_published.lower() == "true"
            qs = qs.filter(is_published=is_published)

        qs = qs.select_related(
            "node",
            "node__parent",
            "node__parent__parent",
        )
        return qs.order_by("-updated_at")[:limit]
