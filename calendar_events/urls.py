"""URL configuration for calendar app."""

from django.urls import path

from calendar_events.views import (
    CalendarEventAdminDetailView,
    CalendarEventAdminListCreateView,
    CalendarEventDetailView,
    CalendarEventListView,
)

urlpatterns = [
    # Public
    path(
        "events/",
        CalendarEventListView.as_view(),
        name="calendar-event-list",
    ),
    # Admin
    path(
        "events/admin/",
        CalendarEventAdminListCreateView.as_view(),
        name="calendar-event-admin-list-create",
    ),
    path(
        "events/admin/<str:pk>/",
        CalendarEventAdminDetailView.as_view(),
        name="calendar-event-admin-detail",
    ),
    path(
        "events/<str:pk>/",
        CalendarEventDetailView.as_view(),
        name="calendar-event-detail",
    ),
]
