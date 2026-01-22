"""URL configuration for CMS policies."""

from django.urls import path

from cms.policies.views import PolicyPageAdminDetailView, PolicyPageAdminListCreateView, PolicyPageListView

urlpatterns = [
    # Public
    path(
        "",
        PolicyPageListView.as_view(),
        name="policies-list",
    ),
    # Admin (must be BEFORE the <slug>/ route to avoid collisions like "admin")
    path(
        "admin/",
        PolicyPageAdminListCreateView.as_view(),
        name="policies-admin-list-create",
    ),
    path(
        "admin/<str:pk>/",
        PolicyPageAdminDetailView.as_view(),
        name="policies-admin-detail",
    ),
    # Public detail
    path(
        "<str:slug>/",
        PolicyPageListView.as_view(),
        name="policies-detail",
    ),
]
