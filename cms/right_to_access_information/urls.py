"""URL configuration for right_to_access_information app."""

from django.urls import path

from .views import RightToAccessInformationCreateUpdateView, RightToAccessInformationListView

urlpatterns = [
    path(
        "",
        RightToAccessInformationListView.as_view(),
        name="right-to-access-information-list",
    ),
    path(
        "admin/",
        RightToAccessInformationCreateUpdateView.as_view(),
        name="right-to-access-information-admin",
    ),
]
