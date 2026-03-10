"""URL configuration for the applications app."""

from django.urls import path

from applications.views import ServiceApplicationDetailView, ServiceApplicationListCreateView

urlpatterns = [
    path(
        "",
        ServiceApplicationListCreateView.as_view(),
        name="service-application-list-create",
    ),
    path(
        "<str:pk>/",
        ServiceApplicationDetailView.as_view(),
        name="service-application-detail",
    ),
]
