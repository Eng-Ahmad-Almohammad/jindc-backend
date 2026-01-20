"""URL configuration for CMS app."""

from django.urls import path

from cms.feedback.views import (
    FeedbackAdminListView,
    FeedbackCategoryListView,
    FeedbackPublicCreateView,
    FeedbackReplyView,
)

urlpatterns = [
    # Public feedback endpoints
    path(
        "",
        FeedbackPublicCreateView.as_view(),
        name="feedback-public-create",
    ),
    path(
        "categories/",
        FeedbackCategoryListView.as_view(),
        name="feedback-categories-list",
    ),
    # Admin feedback endpoints
    path(
        "admin/",
        FeedbackAdminListView.as_view(),
        name="feedback-admin-list",
    ),
    path(
        "admin/<str:id>/reply/",
        FeedbackReplyView.as_view(),
        name="feedback-reply",
    ),
]
