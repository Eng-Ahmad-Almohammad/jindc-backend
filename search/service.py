"""Search service."""

from .providers.content_nodes import ContentNodeSearchProvider
from .providers.dashboard import DashboardSearchProvider
from .providers.dataset import DatasetSearchProvider
from .providers.district import DistrictSearchProvider
from .providers.governorate import GovernorateSearchProvider
from .providers.kpi import KPISearchProvider
from .providers.kpi_with_trends import KPIWithTrendsSearchProvider
from .providers.region import RegionSearchProvider
from .utils import contains_arabic, normalize_arabic


class SearchService:
    """Search service."""

    # Default providers for suggestions (most commonly searched)
    DEFAULT_SUGGESTION_PROVIDERS = [
        "content_nodes",
        "datasets",
        "dashboards",
        "kpis",
        "kpi_with_trends",
    ]
    CATEGORY_AWARE_PROVIDERS = {
        "content_nodes",
        "datasets",
        "dashboards",
        "kpis",
        "kpi_with_trends",
    }

    def __init__(self: "SearchService") -> None:
        """Initialize search service."""
        # Register all providers here
        self.available_providers = {
            "content_nodes": ContentNodeSearchProvider(),
            "datasets": DatasetSearchProvider(),
            "dashboards": DashboardSearchProvider(),
            "kpis": KPISearchProvider(),
            "kpi_with_trends": KPIWithTrendsSearchProvider(),
            "governorates": GovernorateSearchProvider(),
            "regions": RegionSearchProvider(),
            "districts": DistrictSearchProvider(),
        }

    def search(
        self: "SearchService",
        query: str,
        limit: int = 10,
        provider_names: list[str] | None = None,
        **filters: dict,
    ) -> list[dict]:
        """Run search across selected providers."""
        if not provider_names:
            # Default to all
            provider_names = list(self.available_providers.keys())

        results = []
        categories_filter = filters.get("categories")
        for name in provider_names:
            provider = self.available_providers.get(name)
            if not provider:
                continue
            if categories_filter and name not in self.CATEGORY_AWARE_PROVIDERS:
                # Prevent cross-category leakage from providers that do not implement
                # category filtering (e.g. region/governorate/district).
                continue

            provider_results = provider.search(query, limit=limit, **filters)
            for item in provider_results:
                item["source"] = name
            results.extend(provider_results)

        return results

    def autocomplete(  # noqa: C901
        self: "SearchService",
        query: str,
        limit: int = 5,
        **filters: dict,
    ) -> list[str]:
        """Return distinct title strings that match the query for autocomplete.

        Args:
            query: Search query (minimum 2 characters)
            limit: Maximum number of completions to return (default 5)

        Returns:
            List of distinct title strings (English and Arabic mixed, deduplicated)
        """
        if not query or len(query) < 2:
            return []

        completions: set[str] = set()
        query_lower = query.lower()
        is_arabic_query = contains_arabic(query)
        normalized_query_ar = normalize_arabic(query) if is_arabic_query else ""

        # Calculate per-provider limit (fetch just enough to fill the total limit)
        # We need a small buffer since some results may be duplicates
        per_provider_limit = max(
            2,
            (limit // len(self.DEFAULT_SUGGESTION_PROVIDERS)) + 1,
        )

        # Search across main content providers
        for name in self.DEFAULT_SUGGESTION_PROVIDERS:
            provider = self.available_providers.get(name)
            if not provider:
                continue

            # Stop if we already have enough completions
            if len(completions) >= limit:
                break

            # Get suggestions from provider
            suggestions = provider.suggest(query, limit=per_provider_limit)
            if filters.get("categories"):
                # Reuse provider search when category scoping is required, since
                # suggest() is intentionally lightweight and category-agnostic.
                suggestions = provider.search(
                    query,
                    limit=per_provider_limit,
                    **filters,
                )

            for item in suggestions:
                # Add matching titles to completions
                title_en = item.get("title_en") or ""
                title_ar = item.get("title_ar") or ""

                # Add English title if it matches
                if not is_arabic_query and title_en and query_lower in title_en.lower():
                    completions.add(title_en)

                # Add Arabic title if it matches
                if title_ar and query in title_ar:
                    completions.add(title_ar)

                # Stop early if we have enough
                if len(completions) >= limit:
                    break

        # Arabic fallback: provider.suggest() is title-focused and can miss
        # relevant results that match in description/other weighted fields.
        # Reuse full search when completions are still short.
        if contains_arabic(query) and len(completions) < limit:
            for name in self.DEFAULT_SUGGESTION_PROVIDERS:
                provider = self.available_providers.get(name)
                if not provider:
                    continue
                if len(completions) >= limit:
                    break

                results = provider.search(query, limit=per_provider_limit, **filters)
                for item in results:
                    title_en = item.get("title_en") or item.get("name_en") or ""
                    title_ar = item.get("title_ar") or item.get("name_ar") or ""

                    if (
                        not is_arabic_query
                        and title_en
                        and query_lower in title_en.lower()
                    ):
                        completions.add(title_en)
                    if title_ar and (
                        (
                            is_arabic_query
                            and normalized_query_ar in normalize_arabic(title_ar)
                        )
                        or (not is_arabic_query and query in title_ar)
                    ):
                        completions.add(title_ar)

                    if len(completions) >= limit:
                        break

        # Sort completions: exact prefix matches first, then by length
        sorted_completions = sorted(
            completions,
            key=lambda x: (
                not x.lower().startswith(query_lower) and not x.startswith(query),
                len(x),
            ),
        )

        return sorted_completions[:limit]
