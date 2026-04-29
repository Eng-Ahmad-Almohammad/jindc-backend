import pytest
from django.db import connection

from search.providers.content_nodes import ContentNodeSearchProvider
from search.providers.dashboard import DashboardSearchProvider
from search.providers.dataset import DatasetSearchProvider
from search.providers.district import DistrictSearchProvider
from search.providers.governorate import GovernorateSearchProvider
from search.providers.kpi import KPISearchProvider
from search.providers.kpi_with_trends import KPIWithTrendsSearchProvider
from search.providers.region import RegionSearchProvider


class _BuildHelperCalled(Exception):
    pass


class _ContainsArabicCalled(Exception):
    pass


@pytest.mark.parametrize(
    ("provider", "module_path"),
    [
        (ContentNodeSearchProvider(), "search.providers.content_nodes"),
        (DashboardSearchProvider(), "search.providers.dashboard"),
        (DatasetSearchProvider(), "search.providers.dataset"),
        (DistrictSearchProvider(), "search.providers.district"),
        (GovernorateSearchProvider(), "search.providers.governorate"),
        (KPISearchProvider(), "search.providers.kpi"),
        (KPIWithTrendsSearchProvider(), "search.providers.kpi_with_trends"),
        (RegionSearchProvider(), "search.providers.region"),
    ],
)
@pytest.mark.django_db
def test_all_providers_use_shared_build_language_queries(
    provider, module_path, monkeypatch
):
    def _raise_build_call(_query):
        raise _BuildHelperCalled()

    monkeypatch.setattr(f"{module_path}.build_language_queries", _raise_build_call)

    with pytest.raises(_BuildHelperCalled):
        provider._search_postgres("اختبار")


@pytest.mark.parametrize(
    ("provider", "module_path"),
    [
        (ContentNodeSearchProvider(), "search.providers.content_nodes"),
        (DashboardSearchProvider(), "search.providers.dashboard"),
        (DatasetSearchProvider(), "search.providers.dataset"),
        (DistrictSearchProvider(), "search.providers.district"),
        (GovernorateSearchProvider(), "search.providers.governorate"),
        (KPISearchProvider(), "search.providers.kpi"),
        (KPIWithTrendsSearchProvider(), "search.providers.kpi_with_trends"),
        (RegionSearchProvider(), "search.providers.region"),
    ],
)
@pytest.mark.django_db
def test_all_providers_use_shared_contains_arabic(provider, module_path, monkeypatch):
    monkeypatch.setattr(
        f"{module_path}.build_language_queries",
        lambda _query: ("abc", "abc", "abc", "abc"),
    )

    def _raise_contains_call(_query):
        raise _ContainsArabicCalled()

    monkeypatch.setattr(f"{module_path}.contains_arabic", _raise_contains_call)

    if module_path == "search.providers.dataset" and connection.vendor != "postgresql":
        pytest.skip(
            "Dataset _search_postgres uses JSONPath only supported on PostgreSQL"
        )

    with pytest.raises(_ContainsArabicCalled):
        provider._search_postgres("abc")
