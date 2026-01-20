"""URL configuration for contact_us app."""

from django.urls import path

from .views import ContactUsCreateUpdateView, ContactUsListView

urlpatterns = [
    path(
        "",
        ContactUsListView.as_view(),
        name="contact-us-list",
    ),
    path(
        "admin/",
        ContactUsCreateUpdateView.as_view(),
        name="contact-us-admin",
    ),
]
