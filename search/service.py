"""Search service."""

from .providers.content_nodes import ContentNodeSearchProvider
from .providers.dashboard import DashboardSearchProvider
from .providers.dataset import DatasetSearchProvider
from .providers.district import DistrictSearchProvider
from .providers.governorate import GovernorateSearchProvider
from .providers.kpi import KPISearchProvider
from .providers.kpi_with_trends import KPIWithTrendsSearchProvider
from .providers.region import RegionSearchProvider


class SearchService:
    """Search service."""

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
        for name in provider_names:
            provider = self.available_providers.get(name)
            if not provider:
                continue

            provider_results = provider.search(query, limit=limit, **filters)
            for item in provider_results:
                item["source"] = name
            results.extend(provider_results)

        return results
