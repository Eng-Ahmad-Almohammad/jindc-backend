"""District search provider."""

from typing import Any, Dict, Optional

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector, TrigramWordSimilarity
from django.db import connection
from django.db.models import F, FloatField, Q
from django.db.models.functions import Coalesce
from django.db.models.query import QuerySet

from content.models import District

from ..utils import build_language_queries, contains_arabic, is_short_arabic_query, sanitize_search_text
from .base import BaseSearchProvider


class DistrictSearchProvider(BaseSearchProvider):
    """District search provider."""

    name: str = "districts"

    def search(
        self: "DistrictSearchProvider",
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

        return [self._serialize_district(district) for district in qs]

    def _serialize_district(
        self: "DistrictSearchProvider",
        district: District,
    ) -> Dict[str, Any]:
        """Serialize a district with governorate and region information."""
        governorate = district.governorate
        return {
            "id": str(district.id),
            "type": "district",
            "title_en": district.name_en,
            "title_ar": district.name_ar,
            "description_en": district.description_en,
            "description_ar": district.description_ar,
            "parent": self._serialize_governorate(governorate),
            "rank": getattr(district, "total_rank", 0.0),
        }

    def _serialize_governorate(
        self: "DistrictSearchProvider",
        governorate: Optional[Any],
    ) -> Optional[Dict[str, Any]]:
        """Serialize governorate with region."""
        if governorate is None:
            return None
        return {
            "id": str(governorate.id),
            "type": "governorate",
            "title_en": governorate.name_en,
            "title_ar": governorate.name_ar,
            "description_en": getattr(governorate, "description_en", None),
            "description_ar": getattr(governorate, "description_ar", None),
            "code": getattr(governorate, "code", None),
            "parent": self._serialize_region(getattr(governorate, "region", None)),
        }

    def _serialize_region(
        self: "DistrictSearchProvider",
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
        self: "DistrictSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[District]:
        """Search districts using PostgreSQL full-text search."""
        query_en, query_ar, raw_query_en, raw_query_ar = build_language_queries(query)
        if not query_en and not query_ar:
            return District.objects.none()

        # 1. FTS Query - use language-specific normalization and prefix rules
        search_query_en = SearchQuery(raw_query_en, config="english", search_type="raw")
        search_query_ar = SearchQuery(raw_query_ar, config="arabic", search_type="raw")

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
        qs = District.objects.annotate(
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

        qs = qs.select_related("governorate", "governorate__region")
        return qs.order_by("-total_rank")[:limit]

    # -------------------------------------------------------
    # SQLite Fallback Search
    # -------------------------------------------------------
    def _search_sqlite(
        self: "DistrictSearchProvider",
        query: str,
        limit: int = 10,
        **filters: dict,
    ) -> QuerySet[District]:
        """Fallback for SQLite: simple icontains search."""
        qs = District.objects.filter(
            Q(name_en__icontains=query)
            | Q(name_ar__icontains=query)
            | Q(description_en__icontains=query)
            | Q(description_ar__icontains=query)  # noqa: C812
        )

        qs = qs.select_related("governorate", "governorate__region")
        return qs.order_by("-updated_at")[:limit]

    # -------------------------------------------------------
    # Suggestions (Lightweight Autocomplete)
    # -------------------------------------------------------
    def suggest(
        self: "DistrictSearchProvider",
        query: str,
        limit: int = 5,
    ) -> list[dict]:
        """Return lightweight suggestions for autocomplete."""
        if not query or len(query) < 2:
            return []

        qs = District.objects.filter(
            Q(name_en__icontains=query) | Q(name_ar__icontains=query)  # noqa: C812
        ).only("id", "name_en", "name_ar")[:limit]

        return [
            {
                "id": str(district.id),
                "type": "district",
                "title_en": district.name_en,
                "title_ar": district.name_ar,
            }
            for district in qs
        ]
