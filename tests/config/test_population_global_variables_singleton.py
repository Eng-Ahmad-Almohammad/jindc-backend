import pytest

from config.models import PopulationGlobalVariables


@pytest.mark.django_db
def test_population_global_variables_public_list_empty(api_client):
    resp = api_client.get("/api/v1/config/population-global-variables/")
    assert resp.status_code == 200
    assert resp.json()["data"] == []


@pytest.mark.django_db
def test_population_global_variables_admin_upsert_creates_when_permissions_disabled(
    api_client, settings
):
    settings.ENABLE_PERMISSIONS = False

    payload = {
        "growth_rate_of_jordanian_population": 0.01,
        "number_of_jordanian_population_in_end_of_year": 11000000,
        "male_population_percentage": 0.51,
        "female_population_percentage": 0.49,
        "growth_rate_of_non_jordanian_population": 0.02,
        "number_of_non_jordanian_population_in_end_of_year": 1500000,
    }

    resp = api_client.post(
        "/api/v1/config/population-global-variables/admin/",
        data=payload,
        format="json",
    )
    assert resp.status_code == 201
    assert PopulationGlobalVariables.objects.count() == 1
