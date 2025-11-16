import pytest

from search.service import SearchService


class DummyProvider:
    """Simple provider stub for SearchService tests."""

    def __init__(self, results):
        self.results = results
        self.calls = []

    def search(self, query, limit=10, **filters):
        self.calls.append({"query": query, "limit": limit, "filters": filters})
        return list(self.results)


def test_search_service_defaults_to_all_providers():
    """When no providers specified, SearchService should query all registered providers."""
    service = SearchService()
    provider = DummyProvider([{"id": 1}])
    service.available_providers = {"dummy": provider}

    results = service.search("economy")

    assert results == [{"id": 1, "source": "dummy"}]
    assert provider.calls == [{"query": "economy", "limit": 10, "filters": {}}]


def test_search_service_filters_by_provider_name():
    """Search should ignore unknown providers and only call requested ones."""
    service = SearchService()
    matching_provider = DummyProvider([{"id": 2}])
    ignored_provider = DummyProvider([{"id": 3}])
    service.available_providers = {
        "matching": matching_provider,
        "ignored": ignored_provider,
    }

    results = service.search(
        "traffic",
        limit=5,
        provider_names=["matching", "missing"],
        region="mena",
    )

    assert results == [{"id": 2, "source": "matching"}]
    assert matching_provider.calls == [
        {"query": "traffic", "limit": 5, "filters": {"region": "mena"}}
    ]
    assert ignored_provider.calls == []


def test_search_service_handles_providers_returning_multiple_items():
    """Search should append source metadata to each result from providers."""
    service = SearchService()
    provider = DummyProvider([{"id": 1}, {"id": 2}])
    service.available_providers = {"dummy": provider}

    results = service.search("population", limit=3)

    assert results == [
        {"id": 1, "source": "dummy"},
        {"id": 2, "source": "dummy"},
    ]
    assert provider.calls[0]["limit"] == 3
