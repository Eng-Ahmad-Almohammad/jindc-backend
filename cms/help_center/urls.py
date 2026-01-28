"""URL configuration for CMS help center."""

from django.urls import path

from cms.help_center.views import HelpCenterAdminDetailView, HelpCenterAdminListCreateView, HelpCenterListView

urlpatterns = [
    # Public
    path(
        "",
        HelpCenterListView.as_view(),
        name="help-center-list",
    ),
    # Admin
    path(
        "admin/",
        HelpCenterAdminListCreateView.as_view(),
        name="help-center-admin-list-create",
    ),
    path(
        "admin/<str:pk>/",
        HelpCenterAdminDetailView.as_view(),
        name="help-center-admin-detail",
    ),
]
