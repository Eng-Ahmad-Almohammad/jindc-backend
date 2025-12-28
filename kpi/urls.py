"""URL configuration for kpi app."""

from django.urls import path

from kpi.views import (
    KPIAdminAvailablePlacementsView,
    KPIAdminListCreateView,
    KPIAdminPreviewView,
    KPIAdminRefreshView,
    KPIAdminRetrieveUpdateDestroyView,
    KPIListView,
)

urlpatterns = [
    # Public KPI endpoints (use cached DB values, read-only)
    path(
        "",
        KPIListView.as_view(),
        name="kpi-list",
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
        "admin/<str:id>/",
        KPIAdminRetrieveUpdateDestroyView.as_view(),
        name="kpi-admin-retrieve-update-destroy",
    ),
]
