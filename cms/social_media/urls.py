"""URL configuration for CMS social media."""

from django.urls import path

from cms.social_media.views import SocialMediaAdminDetailView, SocialMediaAdminListCreateView, SocialMediaListView

urlpatterns = [
    # Public
    path(
        "",
        SocialMediaListView.as_view(),
        name="social-media-list",
    ),
    # Admin
    path(
        "admin/",
        SocialMediaAdminListCreateView.as_view(),
        name="social-media-admin-list-create",
    ),
    path(
        "admin/<str:pk>/",
        SocialMediaAdminDetailView.as_view(),
        name="social-media-admin-detail",
    ),
]
