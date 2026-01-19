"""Region search provider."""

import contextlib
import re
from typing import Any, Dict

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector, TrigramWordSimilarity
from django.db import connection
from django.db.models import F, FloatField, Q
from django.db.models.functions import Coalesce
from django.db.models.query import QuerySet

from content.models import Governorate, Region

from .base import BaseSearchProvider


class RegionSearchProvider(BaseSearchProvider):
    """Region search provider."""

    name: str = "regions"

    def search(
        self: "RegionSearchProvider",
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

        return [self._serialize_region(region) for region in qs]

    def _serialize_region(
        self: "RegionSearchProvider",
        region: Region,
    ) -> Dict[str, Any]:
        """Serialize a region with connected governorates."""
        governorates_list = []
        with contextlib.suppress(AttributeError):
            for gov in region.governorates.all():
                governorates_list.append(self._serialize_governorate(gov))

        return {
            "id": str(region.id),
            "type": "region",
            "title_en": region.name_en,
            "title_ar": region.name_ar,
            "description_en": region.description_en,
            "description_ar": region.description_ar,
            "parent": None,
            "governorates": governorates_list,
            "rank": getattr(region, "total_rank", 0.0),
        }

    def _serialize_governorate(
        self: "RegionSearchProvider",
        governorate: Governorate,
    ) -> Dict[str, Any]:
        """Serialize a governorate."""
        return {
            "id": str(governorate.id),
            "type": "governorate",
            "title_en": governorate.name_en,
            "title_ar": governorate.name_ar,
            "description_en": getattr(governorate, "description_en", None),
            "description_ar": getattr(governorate, "description_ar", None),
            "code": governorate.code,
        }

    # -------------------------------------------------------
    # PostgreSQL Full-Text Search
    # -------------------------------------------------------
    def _search_postgres(
        self: "RegionSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[Region]:
        """Search regions using PostgreSQL full-text search."""
        sanitized = re.sub(r"[!&|:<']", "", query).strip()
        if not sanitized:
            return Region.objects.none()

        # 1. FTS Query - use prefix search for words > 3 chars
        terms = sanitized.split()
        raw_query = " & ".join(f"{t}:*" if len(t) > 3 else t for t in terms)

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

        # 2. Annotation with Coalesce to prevent NULL issues
        qs = Region.objects.annotate(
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

        qs = qs.prefetch_related("governorates")
        return qs.order_by("-total_rank")[:limit]

    # -------------------------------------------------------
    # SQLite Fallback Search
    # -------------------------------------------------------
    def _search_sqlite(
        self: "RegionSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[Region]:
        """Fallback for SQLite: simple icontains search."""
        qs = Region.objects.filter(
            Q(name_en__icontains=query)
            | Q(name_ar__icontains=query)
            | Q(description_en__icontains=query)
            | Q(description_ar__icontains=query)  # noqa: C812
        )

        qs = qs.prefetch_related("governorates")
        return qs.order_by("-updated_at")[:limit]

    # -------------------------------------------------------
    # Suggestions (Lightweight Autocomplete)
    # -------------------------------------------------------
    def suggest(
        self: "RegionSearchProvider",
        query: str,
        limit: int = 5,
    ) -> list[dict]:
        """Return lightweight suggestions for autocomplete."""
        if not query or len(query) < 2:
            return []

        qs = Region.objects.filter(
            Q(name_en__icontains=query) | Q(name_ar__icontains=query)  # noqa: C812
        ).only("id", "name_en", "name_ar")[:limit]

        return [
            {
                "id": str(region.id),
                "type": "region",
                "title_en": region.name_en,
                "title_ar": region.name_ar,
            }
            for region in qs
        ]
