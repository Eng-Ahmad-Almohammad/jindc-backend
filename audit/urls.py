"""URL routes for audit read endpoints."""

from django.urls import path

from audit.views import AuditLogDetailView, AuditLogListView

urlpatterns = [
    path("logs/", AuditLogListView.as_view(), name="audit-log-list"),
    path("logs/<str:id>/", AuditLogDetailView.as_view(), name="audit-log-detail"),
]
