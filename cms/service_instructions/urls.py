"""URL configuration for CMS service instructions."""

from django.urls import path

from cms.service_instructions.views import (
    ServiceInstructionAdminDetailView,
    ServiceInstructionAdminListCreateView,
    ServiceInstructionListView,
)

urlpatterns = [
    # Public
    path(
        "",
        ServiceInstructionListView.as_view(),
        name="service-instruction-list",
    ),
    # Admin
    path(
        "admin/",
        ServiceInstructionAdminListCreateView.as_view(),
        name="service-instruction-admin-list-create",
    ),
    path(
        "admin/<str:pk>/",
        ServiceInstructionAdminDetailView.as_view(),
        name="service-instruction-admin-detail",
    ),
]
