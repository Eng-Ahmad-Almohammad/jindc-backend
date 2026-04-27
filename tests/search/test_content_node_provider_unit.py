from types import SimpleNamespace
from unittest import mock

import pytest

from content.models import ContentNode
from search.providers.content_nodes import ContentNodeSearchProvider


@pytest.fixture
def provider():
    return ContentNodeSearchProvider()


@pytest.mark.django_db
def test_search_uses_postgres_backend(monkeypatch, provider):
    """When vendor is postgresql the provider should use _search_postgres."""
    node = ContentNode.objects.create(
        type="topic",
        name_en="Economy",
        name_ar="الاقتصاد",
        description_en="Overview",
        description_ar="نظرة عامة",
    )

    calls = {}

    def fake_postgres(self, query, limit=10, **filters):
        calls["params"] = {"query": query, "limit": limit, "filters": filters}
        return [node]

    def unexpected_sqlite(*args, **kwargs):  # pragma: no cover - safety guard
        raise AssertionError("SQLite backend should not be invoked")

    monkeypatch.setattr(
        "search.providers.content_nodes.connection",
        SimpleNamespace(vendor="postgresql"),
    )
    monkeypatch.setattr(ContentNodeSearchProvider, "_search_postgres", fake_postgres)
    monkeypatch.setattr(ContentNodeSearchProvider, "_search_sqlite", unexpected_sqlite)

    results = provider.search("economy", limit=3, type="topic")

    assert calls["params"] == {
        "query": "economy",
        "limit": 3,
        "filters": {"type": "topic"},
    }
    assert results == [
        {
            "id": node.id,
            "type": "topic",
            "title_en": "Economy",
            "title_ar": "الاقتصاد",
            "description_en": "Overview",
            "description_ar": "نظرة عامة",
            "parent": None,
            "rank": getattr(node, "total_rank", 0.0),
        }
    ]


@pytest.mark.django_db
def test_search_sqlite_filters_and_serializes_parents(monkeypatch, provider):
    """SQLite fallback should search text fields and include recursive parent data."""
    parent = ContentNode.objects.create(
        type="topic",
        name_en="Transport",
        name_ar="النقل",
        description_en="Transport data",
        description_ar="بيانات النقل",
    )
    section = ContentNode.objects.create(
        type="section",
        parent=parent,
        name_en="Road Traffic",
        name_ar="حركة المرور",
        description_en="Traffic indicators",
        description_ar="مؤشرات المرور",
    )
    folder = ContentNode.objects.create(
        type="folder",
        parent=section,
        name_en="Yearly Reports",
        name_ar="تقارير سنوية",
        description_en="Reports for 2024",
        description_ar="تقارير لعام 2024",
    )

    monkeypatch.setattr(
        "search.providers.content_nodes.connection", SimpleNamespace(vendor="sqlite")
    )

    # Without workflow, published-only search returns nothing; test SQLite text matching.
    results = provider.search(
        "traffic",
        limit=5,
        type="section",
        is_published="false",
    )

    assert len(results) == 1
    result = results[0]
    assert result["id"] == section.id
    assert result["parent"]["id"] == parent.id
    assert result["parent"]["parent"] is None

    # When filtering by folder type we should retrieve the nested folder and its parent chain
    folder_results = provider.search(
        "reports",
        limit=5,
        type="folder",
        is_published="false",
    )
    assert len(folder_results) == 1
    folder_result = folder_results[0]
    assert folder_result["id"] == folder.id
    assert folder_result["parent"]["id"] == section.id
    assert folder_result["parent"]["parent"]["id"] == parent.id


@pytest.mark.django_db
def test_postgres_backend_returns_empty_for_non_alphanumeric(provider, monkeypatch):
    """Queries sanitised to empty string should return no results without invoking Postgres features."""
    monkeypatch.setattr(
        "search.providers.content_nodes.connection",
        SimpleNamespace(vendor="postgresql"),
    )

    qs = provider._search_postgres("!!!")

    assert list(qs) == []
