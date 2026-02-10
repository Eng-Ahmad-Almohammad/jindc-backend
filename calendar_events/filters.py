"""FilterSets for calendar events app."""

from datetime import datetime

import django_filters
from dateutil.relativedelta import relativedelta
from django.db.models import Q, QuerySet

from calendar_events.models import CalendarEvent, RecurrenceChoices
from calendar_events.utils import parse_datetime


class CalendarEventFilter(django_filters.FilterSet):
    """Filters for calendar events list endpoint.

    Supported query params:
    - from_date: DateTime (optional) - Filter events from this date (inclusive)
    - to_date: DateTime (optional) - Filter events until this date (inclusive)
    - topic: string (optional) - Filter by topic ID
    - section: string (optional) - Filter by section ID
    - recurrence: string (optional) - Filter by recurrence type: 'no_repeat', 'yearly', 'quarterly', 'monthly'
    - search: string (optional) - Search in event names (Arabic and English)
    """

    from_date = django_filters.DateTimeFilter(method="filter_from_date")
    to_date = django_filters.DateTimeFilter(method="filter_to_date")
    topic = django_filters.CharFilter(field_name="topic_id", lookup_expr="exact")
    section = django_filters.CharFilter(field_name="section_id", lookup_expr="exact")
    recurrence = django_filters.ChoiceFilter(
        field_name="recurrence",
        choices=RecurrenceChoices.choices,
    )
    search = django_filters.CharFilter(method="filter_by_search")

    class Meta:
        """Meta options."""

        model = CalendarEvent
        fields = ["from_date", "to_date", "topic", "section", "recurrence"]

    def filter_from_date(
        self: "CalendarEventFilter",
        queryset: QuerySet[CalendarEvent],
        name: str,
        value: str | datetime,
    ) -> QuerySet[CalendarEvent]:
        """No-op: date filtering is handled in filter_queryset."""
        return queryset

    def filter_to_date(
        self: "CalendarEventFilter",
        queryset: QuerySet[CalendarEvent],
        name: str,
        value: str | datetime,
    ) -> QuerySet[CalendarEvent]:
        """No-op: date filtering is handled in filter_queryset."""
        return queryset

    def filter_by_search(
        self: "CalendarEventFilter",
        queryset: QuerySet[CalendarEvent],
        name: str,
        value: str,
    ) -> QuerySet[CalendarEvent]:
        """Filter events by searching in event names (Arabic and English).

        Args:
            queryset: The queryset to filter.
            name: The filter field name (unused).
            value: The search term.

        Returns:
            Filtered queryset matching the search term in name_ar or name_en.
        """
        if not value:
            return queryset

        # Case-insensitive search in both Arabic and English names
        return queryset.filter(
            Q(name_ar__icontains=value) | Q(name_en__icontains=value),
        )

    def filter_queryset(
        self: "CalendarEventFilter",
        queryset: QuerySet[CalendarEvent],
    ) -> QuerySet[CalendarEvent]:
        """Apply filters with efficient database-level filtering for recurring events.

        Handles all date filtering cases:
        - Only from_date: events that could have occurrences >= from_date
        - Only to_date: events that could have occurrences <= to_date
        - Both: events that could have occurrences in the range [from_date, to_date]
        """
        # Apply other filters first (topic, section, recurrence)
        queryset = super().filter_queryset(queryset)

        # Parse date parameters
        from_date_str = self.data.get("from_date")
        to_date_str = self.data.get("to_date")

        from_date = parse_datetime(from_date_str) if from_date_str else None
        to_date = parse_datetime(to_date_str) if to_date_str else None

        # If no date filters, return queryset as-is
        if not from_date and not to_date:
            return queryset

        # Build conditions based on what's provided
        conditions = Q()

        if from_date and to_date:
            # Both dates provided: filter events that could have occurrences in range
            # Non-recurring: simple date range check
            conditions |= Q(
                recurrence=RecurrenceChoices.NO_REPEAT,
                event_date__gte=from_date,
                event_date__lte=to_date,
            )

            # Recurring events: event must start before or at to_date to have occurrences
            # We'll be permissive at DB level and let generate_occurrences do precise filtering
            conditions |= Q(
                recurrence__in=[
                    RecurrenceChoices.YEARLY,
                    RecurrenceChoices.QUARTERLY,
                    RecurrenceChoices.MONTHLY,
                ],
                event_date__lte=to_date,
            )

        elif from_date:
            # Only from_date: events that could have occurrences >= from_date
            # Non-recurring: event_date >= from_date
            conditions |= Q(
                recurrence=RecurrenceChoices.NO_REPEAT,
                event_date__gte=from_date,
            )

            # Recurring: event could produce occurrences >= from_date
            # Be permissive: include if event_date is not too far in the past
            # (rough heuristic: within 10 years)
            max_past_date = from_date - relativedelta(years=10)
            conditions |= Q(
                recurrence__in=[
                    RecurrenceChoices.YEARLY,
                    RecurrenceChoices.QUARTERLY,
                    RecurrenceChoices.MONTHLY,
                ],
                event_date__gte=max_past_date,
            )

        elif to_date:
            # Only to_date: events that could have occurrences <= to_date
            # All events must start before or at to_date
            conditions = Q(event_date__lte=to_date)

        # Apply the date filtering
        if conditions:
            queryset = queryset.filter(conditions)

        return queryset
