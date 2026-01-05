"""URL configuration for superset_integration app."""

from django.urls import include, path
from rest_framework.routers import SimpleRouter

from .views import (
    AvailableChartsView,
    AvailableDashboardsView,
    AvailableDatasetsView,
    AvailableSectionsView,
    DashboardListCreateView,
    DashboardRetrieveUpdateDestroyView,
    DatasetColumnsView,
    DatasetConfigurationCreateView,
    DatasetDataView,
    DatasetViewSet,
    EmbedTokenView,
    PublishedDashboardsView,
    TopicSectionsWithDashboardsView,
)

# Create router
router = SimpleRouter()
router.register(r"datasets", DatasetViewSet, basename="dataset")

urlpatterns = [
    path(
        "datasets/available/",
        AvailableDatasetsView.as_view(),
        name="available-datasets",
    ),
    path(
        "datasets/available/<int:superset_id>/",
        DatasetColumnsView.as_view(),
        name="available-dataset-details",
    ),
    path(
        "datasets/<str:dataset_id>/data/",
        DatasetDataView.as_view(),
        name="dataset-data",
    ),
    # Chart endpoints
    path(
        "chart/",
        AvailableChartsView.as_view(),
        name="available-charts",
    ),
    # Dashboard endpoints using generics
    path(
        "dashboards/",
        DashboardListCreateView.as_view(),
        name="dashboard-list-create",
    ),
    path(
        "dashboards/available/",
        AvailableDashboardsView.as_view(),
        name="available_dashboards",
    ),
    path(
        "dashboards/available-sections/",
        AvailableSectionsView.as_view(),
        name="available-sections",
    ),
    path(
        "dashboards/topic-sections/",
        TopicSectionsWithDashboardsView.as_view(),
        name="topic-sections-with-dashboards",
    ),
    path(
        "dashboards/published/",
        PublishedDashboardsView.as_view(),
        name="published_dashboards",
    ),
    path(
        "dashboards/<str:dashboard_id>/embed-token/",
        EmbedTokenView.as_view(),
        name="embed_token",
    ),
    path(
        "dashboards/<str:id>/",
        DashboardRetrieveUpdateDestroyView.as_view(),
        name="dashboard-retrieve-update-destroy",
    ),
    # Dashboard endpoints (from dashboards app)
    # Dataset Configuration endpoints
    path(
        "dataset-configurations/",
        DatasetConfigurationCreateView.as_view(),
        name="dataset-configuration-create",
    ),
    path("", include(router.urls)),
]
