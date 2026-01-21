"""URL configuration for config app."""

from django.urls import path

from config.views import PopulationGlobalVariablesCreateUpdateView, PopulationGlobalVariablesListView

urlpatterns = [
    path(
        "population-global-variables/",
        PopulationGlobalVariablesListView.as_view(),
        name="population-global-variables-list",
    ),
    path(
        "population-global-variables/admin/",
        PopulationGlobalVariablesCreateUpdateView.as_view(),
        name="population-global-variables-admin",
    ),
]
