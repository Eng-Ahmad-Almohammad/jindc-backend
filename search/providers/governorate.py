"""Governorate search provider."""

import re
from typing import Any, Dict, Optional

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db import connection
from django.db.models import F, Q
from django.db.models.query import QuerySet

from content.models import Governorate

from .base import BaseSearchProvider


class GovernorateSearchProvider(BaseSearchProvider):
    """Governorate search provider."""

    name: str = "governorates"

    def search(
        self: "GovernorateSearchProvider",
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

        return [self._serialize_governorate(gov) for gov in qs]

    def _serialize_governorate(
        self: "GovernorateSearchProvider",
        governorate: Governorate,
    ) -> Dict[str, Any]:
        """Serialize a governorate with region information."""
        return {
            "id": str(governorate.id),
            "type": "governorate",
            "title_en": governorate.name_en,
            "title_ar": governorate.name_ar,
            "description_en": governorate.description_en,
            "description_ar": governorate.description_ar,
            "code": governorate.code,
            "parent": self._serialize_region(governorate.region),
            "rank": getattr(governorate, "rank", None),  # only set for postgres results
        }

    def _serialize_region(
        self: "GovernorateSearchProvider",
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
        self: "GovernorateSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[Governorate]:
        """Search governorates using PostgreSQL full-text search."""
        sanitized = re.sub(r"[!&|:<']", "", query)
        if not sanitized.strip():
            return Governorate.objects.none()

        # Build raw tsquery with prefix search
        terms = sanitized.split()
        raw_query = " & ".join(f"{t}:*" for t in terms)

        search_query_en = SearchQuery(raw_query, config="english", search_type="raw")
        search_query_ar = SearchQuery(raw_query, config="arabic", search_type="raw")

        # Search in governorate names, descriptions, and code
        search_vector_en = (
            SearchVector(
                "name_en",
                weight="A",
                config="english",
            )
            + SearchVector("description_en", weight="B", config="english")
            + SearchVector(
                "code",
                weight="A",
                config="english",
            )
        )
        search_vector_ar = (
            SearchVector(
                "name_ar",
                weight="A",
                config="arabic",
            )
            + SearchVector("description_ar", weight="B", config="arabic")
            + SearchVector(
                "code",
                weight="A",
                config="arabic",
            )
        )

        qs = Governorate.objects.annotate(
            search_en=search_vector_en,
            search_ar=search_vector_ar,
            rank_en=SearchRank(search_vector_en, search_query_en),
            rank_ar=SearchRank(search_vector_ar, search_query_ar),
            rank=F("rank_en") + F("rank_ar"),
        ).filter(Q(search_en=search_query_en) | Q(search_ar=search_query_ar))

        qs = qs.select_related("region")
        return qs.order_by("-rank")[:limit]

    # -------------------------------------------------------
    # SQLite Fallback Search
    # -------------------------------------------------------
    def _search_sqlite(
        self: "GovernorateSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[Governorate]:
        """Fallback for SQLite: simple icontains search."""
        filter_q = Q(name_en__icontains=query)
        filter_q |= Q(name_ar__icontains=query)
        filter_q |= Q(description_en__icontains=query)
        filter_q |= Q(description_ar__icontains=query)
        filter_q |= Q(code__icontains=query)
        qs = Governorate.objects.filter(filter_q)

        qs = qs.select_related("region")
        return qs.order_by("-updated_at")[:limit]
