"""URL configuration for dashboards app."""

from django.urls import path

from . import views

app_name = "dashboards"

urlpatterns = [
    # Dashboard endpoints
    path(
        "available/",
        views.AvailableDashboardsView.as_view(),
        name="available_dashboards",
    ),
    path("publish/", views.PublishDashboardView.as_view(), name="publish_dashboard"),
    path(
        "published/",
        views.PublishedDashboardsView.as_view(),
        name="published_dashboards",
    ),
    path(
        "<int:superset_id>/embed-token/",
        views.EmbedTokenView.as_view(),
        name="embed_token",
    ),
    # Dataset endpoints
    path(
        "datasets/available/",
        views.AvailableDatasetsView.as_view(),
        name="available_datasets",
    ),
    path(
        "datasets/<int:superset_id>/",
        views.DatasetDetailsView.as_view(),
        name="dataset_details",
    ),
    path(
        "datasets/publish/",
        views.PublishDatasetView.as_view(),
        name="publish_dataset",
    ),
    path(
        "datasets/published/",
        views.PublishedDatasetsView.as_view(),
        name="published_datasets",
    ),
    path(
        "datasets/<int:superset_id>/data/",
        views.DatasetDataView.as_view(),
        name="dataset_data",
    ),
]
