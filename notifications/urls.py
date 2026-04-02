"""URL configuration for notifications app."""

from django.urls import path

from notifications.views import (
    DeviceTokenView,
    NotificationDetailView,
    NotificationListView,
    NotificationMarkReadView,
    NotificationPreferencesView,
    UnreadNotificationCountView,
)

urlpatterns = [
    path("", NotificationListView.as_view(), name="notification-list"),
    path(
        "mark-read/",
        NotificationMarkReadView.as_view(),
        name="notification-mark-read",
    ),
    path(
        "unread-count/",
        UnreadNotificationCountView.as_view(),
        name="notification-unread-count",
    ),
    path(
        "preferences/",
        NotificationPreferencesView.as_view(),
        name="notification-preferences",
    ),
    path(
        "device-tokens/",
        DeviceTokenView.as_view(),
        name="notification-device-tokens",
    ),
    path("<str:pk>/", NotificationDetailView.as_view(), name="notification-detail"),
]
