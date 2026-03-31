"""URL configuration for the applications app."""

from django.urls import path

from applications.views import (
    DepartmentDetailView,
    DepartmentListCreateView,
    DepartmentListView,
    DirectorateDetailView,
    DirectorateListCreateView,
    DirectorateListView,
    ExternalEntityExcelApplicationDetailView,
    ExternalEntityExcelApplicationListCreateView,
    LiaisonOfficerRoleListView,
    ServiceApplicationDetailView,
    ServiceApplicationListCreateView,
)

urlpatterns = [
    path(
        "employee/liaison-officer-roles/",
        LiaisonOfficerRoleListView.as_view(),
        name="liaison-officer-role-list",
    ),
    path(
        "employee/external-entity-excel/",
        ExternalEntityExcelApplicationListCreateView.as_view(),
        name="external-entity-excel-application-list-create",
    ),
    path(
        "employee/external-entity-excel/<str:pk>/",
        ExternalEntityExcelApplicationDetailView.as_view(),
        name="external-entity-excel-application-detail",
    ),
    path(
        "",
        ServiceApplicationListCreateView.as_view(),
        name="service-application-list-create",
    ),
    # Public: directorates and departments (list only) – before <str:pk>/
    path(
        "directorates/",
        DirectorateListView.as_view(),
        name="directorate-list",
    ),
    path(
        "departments/",
        DepartmentListView.as_view(),
        name="department-list",
    ),
    # Admin: directorates and departments
    path(
        "admin/directorates/",
        DirectorateListCreateView.as_view(),
        name="directorate-list-create",
    ),
    path(
        "admin/directorates/<str:pk>/",
        DirectorateDetailView.as_view(),
        name="directorate-detail",
    ),
    path(
        "admin/departments/",
        DepartmentListCreateView.as_view(),
        name="department-list-create",
    ),
    path(
        "admin/departments/<str:pk>/",
        DepartmentDetailView.as_view(),
        name="department-detail",
    ),
    # Service application detail – last so "directorates", "departments", "admin" are not captured as pk
    path(
        "<str:pk>/",
        ServiceApplicationDetailView.as_view(),
        name="service-application-detail",
    ),
]
