"""Search service."""

from .providers.content_nodes import ContentNodeSearchProvider
from .providers.dashboard import DashboardSearchProvider
from .providers.dataset import DatasetSearchProvider


class SearchService:
    """Search service."""

    def __init__(self: "SearchService") -> None:
        """Initialize search service."""
        # Register all providers here
        self.available_providers = {
            "content_nodes": ContentNodeSearchProvider(),
            "datasets": DatasetSearchProvider(),
            "dashboards": DashboardSearchProvider(),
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
        for name in provider_names:
            provider = self.available_providers.get(name)
            if not provider:
                continue

            provider_results = provider.search(query, limit=limit, **filters)
            for item in provider_results:
                item["source"] = name
            results.extend(provider_results)

        return results
