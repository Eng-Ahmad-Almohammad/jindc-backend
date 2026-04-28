"""Views for calendar event endpoints."""

from datetime import datetime
import logging
from typing import Any, Dict, List

from django.db.models import Exists, OuterRef, QuerySet
from django.http import HttpResponse
from django.views import View
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.generics import (
    ListAPIView,
    ListCreateAPIView,
    RetrieveAPIView,
    RetrieveDestroyAPIView,
    RetrieveUpdateDestroyAPIView,
)
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response

from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from calendar_events.filters import CalendarEventFilter
from calendar_events.models import CalendarEvent, CalendarEventReminder
from calendar_events.serializers import (
    CalendarEventAdminSerializer,
    CalendarEventReminderSerializer,
    CalendarEventSerializer,
)
from calendar_events.tasks import delete_file_from_storage
from calendar_events.utils import build_calendar_ics, generate_occurrences, parse_datetime
from identity.permissions import HasAccessContext, HasPermissionWithContext

logger = logging.getLogger(__name__)


class CalendarEventListView(ListAPIView):
    """Public list view for calendar events with recurrence expansion.

    - GET /calendar/events/ -> list all calendar events
    - GET /calendar/events/?from_date=2026-01-01T00:00:00Z&to_date=2026-12-31T23:59:59Z -> filter by date range

    Query Parameters:
    - from_date: DateTime (optional) - Filter events from this date (inclusive)
    - to_date: DateTime (optional) - Filter events until this date (inclusive)
    - topic: string (optional) - Filter by topic ID
    - section: string (optional) - Filter by section ID
    - recurrence: string (optional) - Filter by recurrence type

    For recurring events, this view expands them into individual occurrences
    within the specified date range (or next 10 years if not specified).
    """

    serializer_class = CalendarEventSerializer
    permission_classes = [AllowAny]
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = CalendarEventFilter
    queryset = CalendarEvent.objects.select_related("topic", "section").order_by(
        "event_date",
        "-created_at",
    )

    def get_queryset(self: "CalendarEventListView") -> QuerySet:
        """Optionally annotate whether current user has reminders."""
        qs = super().get_queryset()
        user = getattr(self.request, "user", None)
        if user and getattr(user, "is_authenticated", False):
            reminder_exists = CalendarEventReminder.objects.filter(
                user=user,
                calendar_event_id=OuterRef("id"),
            )
            return qs.annotate(has_reminder=Exists(reminder_exists))
        return qs

    def _generate_occurrences_list(
        self: "CalendarEventListView",
        queryset: Any,
        from_date: datetime | None,
        to_date: datetime | None,
    ) -> List[Dict[str, Any]]:
        """Generate occurrences list from queryset.

        Only generates occurrences for events that were already filtered at DB level.
        This is efficient because:
        1. Database filters events that could have occurrences in range
        2. We only generate occurrences for the filtered set (not all events)
        3. generate_occurrences does final filtering to ensure dates are in range
        """
        all_occurrences = []
        # Use iterator() for large querysets to avoid loading all into memory
        for event in queryset.iterator(chunk_size=100):
            occurrences = generate_occurrences(event, from_date, to_date)
            # generate_occurrences already filters to the date range, so we can add all
            all_occurrences.extend(occurrences)
        all_occurrences.sort(key=lambda x: x["occurrence_date"])
        return all_occurrences

    def _serialize_occurrences(
        self: "CalendarEventListView",
        occurrences: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Serialize occurrences with occurrence_date."""
        events = [occ["event"] for occ in occurrences]
        serializer = self.get_serializer(events, many=True)
        serialized_data = serializer.data
        for i, occurrence in enumerate(occurrences):
            serialized_data[i]["occurrence_date"] = occurrence[
                "occurrence_date"
            ].isoformat()
        return serialized_data

    def list(
        self: "CalendarEventListView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """List calendar events with recurrence expansion.

        If from_date and to_date are provided, expands recurring events into occurrences.
        Otherwise, returns events as-is with their original event_date.
        """
        queryset = self.filter_queryset(self.get_queryset())

        from_date = parse_datetime(request.query_params.get("from_date"))
        to_date = parse_datetime(request.query_params.get("to_date"))

        # Only expand occurrences if date range is provided
        if from_date and to_date:
            all_occurrences = self._generate_occurrences_list(
                queryset,
                from_date,
                to_date,
            )
            page = self.paginate_queryset(all_occurrences)
            if page is not None:
                serialized_data = self._serialize_occurrences(page)
                logger.info(
                    "Calendar events listed with occurrence expansion",
                    extra={
                        "event": "calendar_events.list.expanded",
                        "from_date": from_date.isoformat(),
                        "to_date": to_date.isoformat(),
                        "total_occurrences": len(all_occurrences),
                        "page_count": len(page),
                    },
                )
                return self.get_paginated_response(serialized_data)

            serialized_data = self._serialize_occurrences(all_occurrences)
            logger.info(
                "Calendar events listed with occurrence expansion",
                extra={
                    "event": "calendar_events.list.expanded",
                    "from_date": from_date.isoformat(),
                    "to_date": to_date.isoformat(),
                    "total_occurrences": len(all_occurrences),
                },
            )
            return Response(serialized_data)
        else:
            # No date range provided - return events as-is without expansion
            # For recurring events, occurrence_date = event_date
            page = self.paginate_queryset(queryset)
            serializer = self.get_serializer(
                page if page is not None else queryset,
                many=True,
            )

            # Add occurrence_date field (same as event_date when not expanded)
            serialized_data = serializer.data
            for item in serialized_data:
                if "occurrence_date" not in item:
                    item["occurrence_date"] = item.get("event_date")

            if page is not None:
                logger.info(
                    "Calendar events listed without expansion",
                    extra={
                        "event": "calendar_events.list.raw",
                        "page_count": len(page),
                    },
                )
                return self.get_paginated_response(serialized_data)
            logger.info(
                "Calendar events listed without expansion",
                extra={
                    "event": "calendar_events.list.raw",
                    "result_count": len(serialized_data),
                },
            )
            return Response(serialized_data)


class CalendarEventDetailView(RetrieveAPIView):
    """Public detail view for calendar events.

    - GET /calendar/events/{id}/ -> retrieve a single calendar event
    """

    serializer_class = CalendarEventSerializer
    permission_classes = [AllowAny]
    queryset = CalendarEvent.objects.select_related("topic", "section")

    def get_queryset(self: "CalendarEventDetailView") -> QuerySet:
        """Optionally annotate whether current user has reminders."""
        qs = super().get_queryset()
        user = getattr(self.request, "user", None)
        if user and getattr(user, "is_authenticated", False):
            reminder_exists = CalendarEventReminder.objects.filter(
                user=user,
                calendar_event_id=OuterRef("id"),
            )
            return qs.annotate(has_reminder=Exists(reminder_exists))
        return qs


class CalendarEventAdminListCreateView(ListCreateAPIView):
    """Admin list + create for calendar events (for frontend admin UI).

    Supports the same recurrence expansion logic as the public list view.
    - GET (list): Uses CalendarEventSerializer to return topic/section as nested objects
    - POST (create): Uses CalendarEventAdminSerializer to accept topic/section as IDs
    """

    serializer_class = CalendarEventAdminSerializer
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = CalendarEventFilter
    queryset = CalendarEvent.objects.select_related("topic", "section").order_by(
        "event_date",
        "-created_at",
    )

    def get_serializer_class(self: "CalendarEventAdminListCreateView") -> type:
        """Return different serializer based on HTTP method.

        - GET (list): CalendarEventSerializer (returns nested topic/section objects)
        - POST (create): CalendarEventAdminSerializer (accepts topic/section as IDs)
        """
        if self.request.method == "GET":
            return CalendarEventSerializer
        return CalendarEventAdminSerializer

    def _generate_occurrences_list(
        self: "CalendarEventAdminListCreateView",
        queryset: Any,
        from_date: datetime | None,
        to_date: datetime | None,
    ) -> List[Dict[str, Any]]:
        """Generate occurrences list from queryset.

        Only generates occurrences for events that were already filtered at DB level.
        This is efficient because:
        1. Database filters events that could have occurrences in range
        2. We only generate occurrences for the filtered set (not all events)
        3. generate_occurrences does final filtering to ensure dates are in range
        """
        all_occurrences = []
        # Use iterator() for large querysets to avoid loading all into memory
        for event in queryset.iterator(chunk_size=100):
            occurrences = generate_occurrences(event, from_date, to_date)
            # generate_occurrences already filters to the date range, so we can add all
            all_occurrences.extend(occurrences)
        all_occurrences.sort(key=lambda x: x["occurrence_date"])
        return all_occurrences

    def _serialize_occurrences(
        self: "CalendarEventAdminListCreateView",
        occurrences: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Serialize occurrences with occurrence_date."""
        events = [occ["event"] for occ in occurrences]
        serializer = self.get_serializer(events, many=True)
        serialized_data = serializer.data
        for i, occurrence in enumerate(occurrences):
            serialized_data[i]["occurrence_date"] = occurrence[
                "occurrence_date"
            ].isoformat()
        return serialized_data

    def list(
        self: "CalendarEventAdminListCreateView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """List calendar events with recurrence expansion.

        If from_date and to_date are provided, expands recurring events into occurrences.
        Otherwise, returns events as-is with their original event_date.
        """
        queryset = self.filter_queryset(self.get_queryset())

        from_date = parse_datetime(request.query_params.get("from_date"))
        to_date = parse_datetime(request.query_params.get("to_date"))

        # Only expand occurrences if date range is provided
        if from_date and to_date:
            all_occurrences = self._generate_occurrences_list(
                queryset,
                from_date,
                to_date,
            )
            page = self.paginate_queryset(all_occurrences)
            if page is not None:
                serialized_data = self._serialize_occurrences(page)
                return self.get_paginated_response(serialized_data)

            serialized_data = self._serialize_occurrences(all_occurrences)
            return Response(serialized_data)
        else:
            # No date range provided - return events as-is without expansion
            # For recurring events, occurrence_date = event_date
            page = self.paginate_queryset(queryset)
            serializer = self.get_serializer(
                page if page is not None else queryset,
                many=True,
            )

            # Add occurrence_date field (same as event_date when not expanded)
            serialized_data = serializer.data
            for item in serialized_data:
                if "occurrence_date" not in item:
                    item["occurrence_date"] = item.get("event_date")

            if page is not None:
                return self.get_paginated_response(serialized_data)
            return Response(serialized_data)

    def perform_create(
        self: "CalendarEventAdminListCreateView",
        serializer: CalendarEventAdminSerializer,
    ) -> None:
        """Create calendar event and log audit."""
        event = serializer.save()
        logger.info(
            "Calendar event created",
            extra={
                "event": "calendar_events.admin.created",
                "calendar_event_id": str(event.id),
                "is_recurring": bool(event.is_recurring),
                "recurrence": event.recurrence,
            },
        )
        audit_log(
            actor=self.request.user,
            action="created",
            module=AuditModuleChoices.CALENDAR_EVENTS,
            request=self.request,
            data_after=build_audit_snapshot(event),
            content_object=event,
        )

    def get_permissions(
        self: "CalendarEventAdminListCreateView",
    ) -> List[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "POST":
            return [
                HasPermissionWithContext(
                    "calendar_events.calendarevent.write_calendarevent",
                    access_context="EMPLOYEE",
                ),
            ]
        # GET doesn't require permission since public endpoints are open
        return []


class CalendarEventAdminDetailView(RetrieveUpdateDestroyAPIView):
    """Admin retrieve/update/delete for a calendar event (for frontend admin UI).

    - GET (retrieve): Uses CalendarEventSerializer to return topic/section as nested objects
    - PUT/PATCH (update): Uses CalendarEventAdminSerializer to accept topic/section as IDs
    """

    serializer_class = CalendarEventAdminSerializer
    queryset = CalendarEvent.objects.select_related("topic", "section")

    def get_serializer_class(self: "CalendarEventAdminDetailView") -> type:
        """Return different serializer based on HTTP method.

        - GET (retrieve): CalendarEventSerializer (returns nested topic/section objects)
        - PUT/PATCH (update): CalendarEventAdminSerializer (accepts topic/section as IDs)
        """
        if self.request.method == "GET":
            return CalendarEventSerializer
        return CalendarEventAdminSerializer

    def get_permissions(self: "CalendarEventAdminDetailView") -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "GET":
            # GET doesn't require permission since public endpoints are open
            return []
        return [
            HasPermissionWithContext(
                "calendar_events.calendarevent.write_calendarevent",
                access_context="EMPLOYEE",
            ),
        ]

    def update(
        self: "CalendarEventAdminDetailView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Update calendar event and delete old image if image changed."""
        instance = self.get_object()
        old_image_path = instance.image.name if instance.image else None
        _snapshot_before = build_audit_snapshot(instance)

        # Check if image is being updated (present in request data or files)
        is_updating_image = (
            "image" in request.data
            or "image" in request.FILES
            or request.data.get("image") is None  # Explicitly clearing the image
        )

        # Perform the update
        response = super().update(request, *args, **kwargs)

        instance.refresh_from_db()
        _db, _da = diff_snapshots(_snapshot_before, build_audit_snapshot(instance))
        image_changed = False
        audit_log(
            actor=request.user,
            action="updated",
            module=AuditModuleChoices.CALENDAR_EVENTS,
            request=request,
            data_before=_db,
            data_after=_da,
            content_object=instance,
        )

        # Only delete old image if a new image was provided and update was successful
        if is_updating_image and old_image_path:
            instance.refresh_from_db()
            new_image_path = instance.image.name if instance.image else None

            # If image changed (or was cleared), delete the old image asynchronously
            if old_image_path != new_image_path:
                delete_file_from_storage.delay(old_image_path)
                image_changed = True

        logger.info(
            "Calendar event updated",
            extra={
                "event": "calendar_events.admin.updated",
                "calendar_event_id": str(instance.id),
                "changed_fields_count": len(_da),
                "image_changed": image_changed,
            },
        )

        return response

    def destroy(
        self: "CalendarEventAdminDetailView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Delete calendar event and delete associated image."""
        instance = self.get_object()
        image_path = instance.image.name if instance.image else None
        _snapshot_before = build_audit_snapshot(instance)

        audit_log(
            actor=request.user,
            action="deleted",
            module=AuditModuleChoices.CALENDAR_EVENTS,
            request=request,
            data_before=_snapshot_before,
            content_object=instance,
        )

        # Perform the delete
        response = super().destroy(request, *args, **kwargs)

        # Delete the image asynchronously
        if image_path:
            delete_file_from_storage.delay(image_path)

        logger.info(
            "Calendar event deleted",
            extra={
                "event": "calendar_events.admin.deleted",
                "calendar_event_id": str(instance.id),
                "had_image": bool(image_path),
            },
        )

        return response


class CalendarEventReminderListCreateView(ListCreateAPIView):
    """Citizen: list my reminders and create a reminder for a calendar event.

    - GET /calendar/reminders/ -> list reminders for the authenticated user (CITIZEN)
    - POST /calendar/reminders/ -> create reminder (body: calendar_event, reminder_offset)
    """

    serializer_class = CalendarEventReminderSerializer
    pagination_class = LimitOffsetPagination

    def get_permissions(
        self: "CalendarEventReminderListCreateView",
    ) -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        return [
            HasAccessContext(required_context="CITIZEN"),
        ]

    def get_queryset(
        self: "CalendarEventReminderListCreateView",
    ) -> QuerySet:
        """Restrict to current user."""
        return (
            CalendarEventReminder.objects.filter(user=self.request.user)
            .select_related(
                "calendar_event",
                "calendar_event__topic",
                "calendar_event__section",
            )
            .order_by("-created_at")
        )

    def perform_create(
        self: "CalendarEventReminderListCreateView",
        serializer: CalendarEventReminderSerializer,
    ) -> None:
        """Create reminder for current user."""
        reminder = serializer.save(user=self.request.user)
        logger.info(
            "Calendar event reminder created",
            extra={
                "event": "calendar_events.reminder.created",
                "reminder_id": str(reminder.id),
                "calendar_event_id": str(reminder.calendar_event_id),
                "reminder_offset": reminder.reminder_offset,
            },
        )


class CalendarEventReminderDetailView(RetrieveDestroyAPIView):
    """Citizen: retrieve or delete one of my reminders.

    - GET /calendar/reminders/{id}/ -> get reminder
    - DELETE /calendar/reminders/{id}/ -> delete reminder
    """

    serializer_class = CalendarEventReminderSerializer

    def get_permissions(
        self: "CalendarEventReminderDetailView",
    ) -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        return [
            HasAccessContext(required_context="CITIZEN"),
        ]

    def get_queryset(
        self: "CalendarEventReminderDetailView",
    ) -> QuerySet:
        """Restrict to current user."""
        return (
            CalendarEventReminder.objects.filter(
                user=self.request.user,
            )
            .select_related(
                "calendar_event",
                "calendar_event__topic",
                "calendar_event__section",
            )
            .order_by("-created_at")
        )

    def destroy(
        self: "CalendarEventReminderDetailView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Delete reminder and emit a structured lifecycle log."""
        reminder = self.get_object()
        reminder_id = str(reminder.id)
        calendar_event_id = str(reminder.calendar_event_id)
        response = super().destroy(request, *args, **kwargs)
        logger.info(
            "Calendar event reminder deleted",
            extra={
                "event": "calendar_events.reminder.deleted",
                "reminder_id": reminder_id,
                "calendar_event_id": calendar_event_id,
            },
        )
        return response


class CalendarEventICSFeedView(View):
    """Public ICS feed for subscription by URL (Google, Outlook, Apple).

    Plain Django View (not DRF) so Apple/Google/Outlook Accept: text/calendar
    does not trigger 406. GET /calendar/events/feed.ics returns the VCALENDAR.
    """

    def get(
        self: "CalendarEventICSFeedView",
        request: object,
        *args: object,
        **kwargs: object,
    ) -> HttpResponse:
        """Return the global calendar as ICS for URL-based subscription."""
        ics_bytes = build_calendar_ics()
        response = HttpResponse(
            ics_bytes,
            content_type="text/calendar; charset=utf-8",
        )
        response["Content-Disposition"] = 'inline; filename="calendar.ics"'
        response["Cache-Control"] = "public, max-age=3600"
        return response
