"""Region search provider."""

import contextlib
import re
from typing import Any, Dict

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db import connection
from django.db.models import F, Q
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
        engine = connection.vendor  # 'postgresql' or 'sqlite'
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
        # Get governorates for this region (prefetched via prefetch_related)
        governorates_list = []
        with contextlib.suppress(AttributeError):
            # Access the prefetched governorates
            for gov in region.governorates.all():
                governorates_list.append(self._serialize_governorate(gov))

        return {
            "id": str(region.id),
            "type": "region",
            "title_en": region.name_en,
            "title_ar": region.name_ar,
            "description_en": region.description_en,
            "description_ar": region.description_ar,
            "parent": None,  # Regions don't have parents
            "governorates": governorates_list,
            "rank": getattr(region, "rank", None),  # only set for postgres results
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
        sanitized = re.sub(r"[!&|:<']", "", query)
        if not sanitized.strip():
            return Region.objects.none()

        # Build raw tsquery with prefix search
        terms = sanitized.split()
        raw_query = " & ".join(f"{t}:*" for t in terms)

        search_query_en = SearchQuery(raw_query, config="english", search_type="raw")
        search_query_ar = SearchQuery(raw_query, config="arabic", search_type="raw")

        # Search in region names and descriptions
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

        qs = Region.objects.annotate(
            search_en=search_vector_en,
            search_ar=search_vector_ar,
            rank_en=SearchRank(search_vector_en, search_query_en),
            rank_ar=SearchRank(search_vector_ar, search_query_ar),
            rank=F("rank_en") + F("rank_ar"),
        ).filter(Q(search_en=search_query_en) | Q(search_ar=search_query_ar))

        # Prefetch governorates to avoid N+1 queries
        qs = qs.prefetch_related("governorates")

        return qs.order_by("-rank")[:limit]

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
        filter_q = Q(name_en__icontains=query)
        filter_q |= Q(name_ar__icontains=query)
        filter_q |= Q(description_en__icontains=query)
        filter_q |= Q(description_ar__icontains=query)
        qs = Region.objects.filter(filter_q)

        # Prefetch governorates to avoid N+1 queries
        qs = qs.prefetch_related("governorates")

        return qs.order_by("-updated_at")[:limit]
