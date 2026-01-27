"""URL configuration for CMS FAQ."""

from django.urls import path

from cms.faq.views import FAQAdminDetailView, FAQAdminListCreateView, FAQListView

urlpatterns = [
    # Public
    path(
        "",
        FAQListView.as_view(),
        name="faq-list",
    ),
    # Admin
    path(
        "admin/",
        FAQAdminListCreateView.as_view(),
        name="faq-admin-list-create",
    ),
    path(
        "admin/<str:pk>/",
        FAQAdminDetailView.as_view(),
        name="faq-admin-detail",
    ),
]
