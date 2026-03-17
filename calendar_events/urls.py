"""URL configuration for calendar app."""

from django.urls import path

from calendar_events.views import (
    CalendarEventAdminDetailView,
    CalendarEventAdminListCreateView,
    CalendarEventDetailView,
    CalendarEventICSFeedView,
    CalendarEventListView,
    CalendarEventReminderDetailView,
    CalendarEventReminderListCreateView,
)

urlpatterns = [
    # Public
    path(
        "events/",
        CalendarEventListView.as_view(),
        name="calendar-event-list",
    ),
    path(
        "events/feed.ics/",
        CalendarEventICSFeedView.as_view(),
        name="calendar-event-feed",
    ),
    # Citizen reminders
    path(
        "reminders/",
        CalendarEventReminderListCreateView.as_view(),
        name="calendar-event-reminder-list-create",
    ),
    path(
        "reminders/<str:pk>/",
        CalendarEventReminderDetailView.as_view(),
        name="calendar-event-reminder-detail",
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
