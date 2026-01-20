"""URL configuration for CMS app."""

from django.urls import include, path

urlpatterns = [
    # Public feedback endpoints
    path("feedback/", include("cms.feedback.urls")),
]
