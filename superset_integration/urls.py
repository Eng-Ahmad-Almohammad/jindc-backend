"""URL configuration for superset_integration app."""

from django.urls import path

from .views import (
    AvailableChartsView,
    AvailableDashboardsView,
    AvailableDatasetsView,
    AvailableSectionsView,
    DashboardAdminListCreateView,
    DashboardAdminRetrieveUpdateDestroyView,
    DashboardEmbedView,
    DashboardPublicDetailView,
    DashboardPublicListView,
    DashboardSubmitToWorkflowView,
    DatasetAdminListCreateView,
    DatasetAdminRetrieveUpdateDestroyView,
    DatasetColumnsView,
    DatasetConfigurationCreateView,
    DatasetDataView,
    DatasetPublicDetailView,
    DatasetPublicListView,
    DatasetSubmitToWorkflowView,
    EmbedTokenView,
)

urlpatterns = [
    # Dataset admin endpoints
    path(
        "admin/datasets/",
        DatasetAdminListCreateView.as_view(),
        name="admin-dataset-list-create",
    ),
    path(
        "admin/datasets/available/",
        AvailableDatasetsView.as_view(),
        name="available-datasets",
    ),
    path(
        "admin/datasets/available/<int:superset_id>/",
        DatasetColumnsView.as_view(),
        name="available-dataset-details",
    ),
    path(
        "admin/datasets/<str:id>/",
        DatasetAdminRetrieveUpdateDestroyView.as_view(),
        name="admin-dataset-detail",
    ),
    path(
        "admin/datasets/<str:id>/submit-to-workflow/",
        DatasetSubmitToWorkflowView.as_view(),
        name="admin-dataset-submit-to-workflow",
    ),
    # Dataset public endpoints
    path(
        "datasets/",
        DatasetPublicListView.as_view(),
        name="dataset-public-list",
    ),
    # Dataset utility endpoints
    path(
        "datasets/<str:dataset_id>/data/",
        DatasetDataView.as_view(),
        name="dataset-data",
    ),
    path(
        "datasets/<str:id>/",
        DatasetPublicDetailView.as_view(),
        name="dataset-public-detail",
    ),
    # Chart endpoints
    path(
        "chart/",
        AvailableChartsView.as_view(),
        name="available-charts",
    ),
    # Dashboard admin endpoints
    path(
        "admin/dashboards/",
        DashboardAdminListCreateView.as_view(),
        name="admin-dashboard-list-create",
    ),
    path(
        "admin/dashboards/available/",
        AvailableDashboardsView.as_view(),
        name="available_dashboards",
    ),
    path(
        "admin/dashboards/available-sections/",
        AvailableSectionsView.as_view(),
        name="available-sections",
    ),
    path(
        "admin/dashboards/<str:id>/",
        DashboardAdminRetrieveUpdateDestroyView.as_view(),
        name="admin-dashboard-detail",
    ),
    path(
        "admin/dashboards/<str:id>/submit-to-workflow/",
        DashboardSubmitToWorkflowView.as_view(),
        name="admin-dashboard-submit-to-workflow",
    ),
    # Dashboard public endpoints
    path(
        "dashboards/",
        DashboardPublicListView.as_view(),
        name="dashboard-public-list",
    ),
    path(
        "dashboards/<str:dashboard_id>/embed-token/",
        EmbedTokenView.as_view(),
        name="embed_token",
    ),
    path(
        "dashboards/<str:dashboard_id>/embed/",
        DashboardEmbedView.as_view(),
        name="dashboard-embed",
    ),
    path(
        "dashboards/<str:id>/",
        DashboardPublicDetailView.as_view(),
        name="dashboard-public-detail",
    ),
    # Dataset Configuration endpoints
    path(
        "dataset-configurations/",
        DatasetConfigurationCreateView.as_view(),
        name="dataset-configuration-create",
    ),
]
