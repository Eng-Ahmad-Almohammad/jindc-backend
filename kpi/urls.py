"""URL configuration for kpi app."""

from django.urls import path

from kpi.views import (
    GovernorateKPIAdminListCreateView,
    GovernorateKPIAdminRetrieveUpdateDestroyView,
    GovernorateKPIListView,
    KPIAdminAvailablePlacementsView,
    KPIAdminListCreateView,
    KPIAdminPreviewView,
    KPIAdminRefreshView,
    KPIAdminRetrieveUpdateDestroyView,
    KPIListView,
    KPISubmitToWorkflowView,
    KPIWithTrendsAdminAvailablePlacementsView,
    KPIWithTrendsAdminAvailableTopicsView,
    KPIWithTrendsAdminListCreateView,
    KPIWithTrendsAdminPreviewChartView,
    KPIWithTrendsAdminRetrieveUpdateDestroyView,
    KPIWithTrendsPublicDetailView,
    KPIWithTrendsPublicTopicKPIsView,
    KPIWithTrendsPublicTopicsView,
    KPIWithTrendsSubmitToWorkflowView,
)

urlpatterns = [
    # Public KPI endpoints (use cached DB values, read-only)
    path(
        "",
        KPIListView.as_view(),
        name="kpi-list",
    ),
    path(
        "governorate/",
        GovernorateKPIListView.as_view(),
        name="governorate-kpi-list",
    ),
    # Public KPI With Trends endpoints
    path(
        "with-trends/public/topics/",
        KPIWithTrendsPublicTopicsView.as_view(),
        name="kpi-with-trends-public-topics",
    ),
    path(
        "with-trends/public/topic-kpis/",
        KPIWithTrendsPublicTopicKPIsView.as_view(),
        name="kpi-with-trends-public-topic-kpis",
    ),
    path(
        "with-trends/public/<str:id>/",
        KPIWithTrendsPublicDetailView.as_view(),
        name="kpi-with-trends-public-detail",
    ),
    # Admin KPI endpoints (use cached DB values, fast)
    # Put specific paths before parameterized ones to avoid URL conflicts
    path(
        "admin/available-placements/",
        KPIAdminAvailablePlacementsView.as_view(),
        name="kpi-admin-available-placements",
    ),
    path(
        "admin/",
        KPIAdminListCreateView.as_view(),
        name="kpi-admin-list-create",
    ),
    path(
        "governorate/admin/",
        GovernorateKPIAdminListCreateView.as_view(),
        name="governorate-kpi-admin-list-create",
    ),
    path(
        "admin/<str:id>/preview/",
        KPIAdminPreviewView.as_view(),
        name="kpi-admin-preview",
    ),
    path(
        "admin/<str:id>/refresh/",
        KPIAdminRefreshView.as_view(),
        name="kpi-admin-refresh",
    ),
    path(
        "admin/<str:id>/submit-to-workflow/",
        KPISubmitToWorkflowView.as_view(),
        name="kpi-admin-submit-to-workflow",
    ),
    path(
        "admin/<str:id>/",
        KPIAdminRetrieveUpdateDestroyView.as_view(),
        name="kpi-admin-retrieve-update-destroy",
    ),
    path(
        "governorate/admin/<str:id>/",
        GovernorateKPIAdminRetrieveUpdateDestroyView.as_view(),
        name="governorate-kpi-admin-retrieve-update-destroy",
    ),
    # KPI With Trends admin endpoints
    path(
        "with-trends/admin/available-placements/",
        KPIWithTrendsAdminAvailablePlacementsView.as_view(),
        name="kpi-with-trends-admin-available-placements",
    ),
    path(
        "with-trends/admin/available-topics/",
        KPIWithTrendsAdminAvailableTopicsView.as_view(),
        name="kpi-with-trends-admin-available-topics",
    ),
    path(
        "with-trends/admin/preview-chart/",
        KPIWithTrendsAdminPreviewChartView.as_view(),
        name="kpi-with-trends-admin-preview-chart",
    ),
    path(
        "with-trends/admin/",
        KPIWithTrendsAdminListCreateView.as_view(),
        name="kpi-with-trends-admin-list-create",
    ),
    path(
        "with-trends/admin/<str:id>/submit-to-workflow/",
        KPIWithTrendsSubmitToWorkflowView.as_view(),
        name="kpi-with-trends-admin-submit-to-workflow",
    ),
    path(
        "with-trends/admin/<str:id>/",
        KPIWithTrendsAdminRetrieveUpdateDestroyView.as_view(),
        name="kpi-with-trends-admin-retrieve-update-destroy",
    ),
]
