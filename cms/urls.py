"""URL configuration for CMS app."""

from django.urls import path

from .views import FeedbackCategoryListView, FeedbackPublicCreateView

urlpatterns = [
    # Public feedback endpoints
    path(
        "feedback/",
        FeedbackPublicCreateView.as_view(),
        name="feedback-public-create",
    ),
    path(
        "feedback/categories/",
        FeedbackCategoryListView.as_view(),
        name="feedback-categories-list",
    ),
]
