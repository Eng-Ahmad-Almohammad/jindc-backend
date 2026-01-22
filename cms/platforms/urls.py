"""URL configuration for CMS platforms."""

from django.urls import path

from cms.platforms.views import PlatformAdminDetailView, PlatformAdminListCreateView, PlatformListView

urlpatterns = [
    # Public
    path(
        "",
        PlatformListView.as_view(),
        name="platforms-list",
    ),
    # Admin
    path(
        "admin/",
        PlatformAdminListCreateView.as_view(),
        name="platforms-admin-list-create",
    ),
    path(
        "admin/<str:pk>/",
        PlatformAdminDetailView.as_view(),
        name="platforms-admin-detail",
    ),
]
