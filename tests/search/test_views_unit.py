from unittest import mock

import pytest
from rest_framework.test import APIRequestFactory

from search.views import SearchView


@pytest.fixture
def api_factory():
    """Provide DRF request factory."""
    return APIRequestFactory()


def test_search_view_requires_query(api_factory):
    """GET without q parameter should return 400 error."""
    request = api_factory.get("/api/v1/search", {})
    response = SearchView.as_view()(request)

    assert response.status_code == 400
    assert response.data == {"error": "Missing search query"}


def test_search_view_calls_service_with_params(api_factory):
    """SearchView should pass parsed params to SearchService and return results."""
    mock_results = [{"id": 1, "source": "content_nodes"}]

    with mock.patch("search.views.SearchService") as mock_service_cls:
        mock_service_cls.return_value.search.return_value = mock_results

        request = api_factory.get(
            "/api/v1/search",
            {
                "q": "education",
                "limit": "5",
                "providers": "content_nodes, topics ",
                "type": "section",
            },
        )
        response = SearchView.as_view()(request)

    assert response.status_code == 200
    # Check pagination structure
    assert response.data["count"] == 1
    assert response.data["results"] == mock_results
    assert "next" in response.data
    assert "previous" in response.data
    # SearchView uses max_results_per_provider=100 internally for pagination support
    mock_service_cls.return_value.search.assert_called_once_with(
        query="education",
        limit=100,
        provider_names=["content_nodes", "topics"],
        type="section",
    )
