"""Utility functions for calendar events."""

from datetime import datetime, timedelta, timezone as dt_timezone
from typing import Any

from dateutil import parser as date_parser
from dateutil.relativedelta import relativedelta
from django.utils import timezone
from icalendar import Calendar, Event

from calendar_events.models import CalendarEvent, RecurrenceChoices

# UTC for ICS output (Python's datetime.timezone; Django's timezone has no .utc)
UTC = (
    getattr(dt_timezone, "UTC", None)
    or getattr(dt_timezone, "utc", None)
    or dt_timezone(timedelta(0))
)


def parse_datetime(value: str | datetime | None) -> datetime | None:
    """Parse datetime from string or return datetime object.

    Ensures the returned datetime is timezone-aware.
    Handles various formats:
    - ISO format with timezone: "2025-01-01T00:00:00Z" or "2025-01-01T00:00:00+00:00"
    - Date-only strings: "2025-01-01"
    - Already parsed datetime objects

    Args:
        value: String, datetime object, or None

    Returns:
        Timezone-aware datetime object or None if parsing fails
    """
    if value is None:
        return None

    if isinstance(value, datetime):
        # If already a datetime, ensure it's timezone-aware
        if timezone.is_naive(value):
            return timezone.make_aware(value)
        return value

    if not isinstance(value, str):
        return None

    try:
        # Handle ISO format with timezone
        if "Z" in value or "+" in value or value.count("-") >= 3:
            # Full ISO format: 2025-01-01T00:00:00Z or 2025-01-01T00:00:00+00:00
            value_clean = value.replace("Z", "+00:00")
            parsed = datetime.fromisoformat(value_clean)
        else:
            # Date only: 2025-01-01
            parsed = date_parser.parse(value)

        # Ensure timezone-aware
        if timezone.is_naive(parsed):
            return timezone.make_aware(parsed)
        return parsed
    except (ValueError, AttributeError, TypeError):
        return None


def _calculate_next_occurrence_date(
    current_date: datetime,
    recurrence: str,
) -> datetime:
    """Calculate the next occurrence date based on recurrence type."""
    if recurrence == RecurrenceChoices.YEARLY:
        return current_date + relativedelta(years=1)
    if recurrence == RecurrenceChoices.QUARTERLY:
        return current_date + relativedelta(months=3)
    if recurrence == RecurrenceChoices.MONTHLY:
        return current_date + relativedelta(months=1)
    return current_date


def _skip_to_first_occurrence_in_range(
    event_date: datetime,
    recurrence: str,
    from_date: datetime,
) -> datetime:
    """Calculate the first occurrence date that falls on or after from_date."""
    if event_date >= from_date:
        return event_date

    if recurrence == RecurrenceChoices.YEARLY:
        # Calculate the occurrence in from_date's year using relativedelta (handles leap years)
        years_to_add = from_date.year - event_date.year
        occurrence_in_from_year = event_date + relativedelta(years=years_to_add)
        # If it's on or after from_date, use it; otherwise use next year
        if occurrence_in_from_year >= from_date:
            return occurrence_in_from_year
        return occurrence_in_from_year + relativedelta(years=1)

    if recurrence == RecurrenceChoices.QUARTERLY:
        # Calculate months difference
        months_diff = (from_date.year - event_date.year) * 12 + (
            from_date.month - event_date.month
        )
        # Calculate the occurrence in the same month as from_date (or closest)
        occurrence_in_from_month = event_date + relativedelta(months=months_diff)
        # If it's on or after from_date, use it; otherwise add one more quarter
        if occurrence_in_from_month >= from_date:
            return occurrence_in_from_month
        return occurrence_in_from_month + relativedelta(months=3)

    if recurrence == RecurrenceChoices.MONTHLY:
        # Calculate months difference
        months_diff = (from_date.year - event_date.year) * 12 + (
            from_date.month - event_date.month
        )
        # Calculate the occurrence in the same month as from_date
        occurrence_in_from_month = event_date + relativedelta(months=months_diff)
        # If it's on or after from_date, use it; otherwise add one more month
        if occurrence_in_from_month >= from_date:
            return occurrence_in_from_month
        return occurrence_in_from_month + relativedelta(months=1)

    return event_date


def _ensure_timezone_aware(dt: datetime) -> datetime:
    """Ensure datetime is timezone-aware."""
    if timezone.is_naive(dt):
        return timezone.make_aware(dt)
    return dt


def generate_occurrences(
    event: CalendarEvent,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
) -> list[dict[str, Any]]:
    """Generate all occurrences of a recurring event within a date range.

    Args:
        event: The calendar event to generate occurrences for.
        from_date: Start date for occurrence generation (optional).
        to_date: End date for occurrence generation (optional).
        If not provided, generates occurrences for the next 10 years.

    Returns:
        List of dictionaries with event data and calculated occurrence_date.
    """
    # Ensure event_date is timezone-aware (it should be, but be safe)
    event_date = _ensure_timezone_aware(event.event_date)

    # For non-recurring events, return single occurrence if in range
    if event.recurrence == RecurrenceChoices.NO_REPEAT:
        occurrence_date = event_date
        if from_date:
            from_date = _ensure_timezone_aware(from_date)
            if occurrence_date < from_date:
                return []
        if to_date:
            to_date = _ensure_timezone_aware(to_date)
            if occurrence_date > to_date:
                return []
        return [
            {
                "event": event,
                "occurrence_date": occurrence_date,
            },
        ]

    # Ensure dates are timezone-aware
    if from_date:
        from_date = _ensure_timezone_aware(from_date)
    else:
        from_date = event_date

    if to_date:
        to_date = _ensure_timezone_aware(to_date)
    else:
        to_date = event_date + relativedelta(years=10)
        to_date = _ensure_timezone_aware(to_date)

    # Start from first occurrence in range (respects from_date, even if before event_date)
    current_date = _skip_to_first_occurrence_in_range(
        event_date,
        event.recurrence,
        from_date,
    )
    current_date = _ensure_timezone_aware(current_date)

    # Generate occurrences until to_date
    occurrences = []
    max_occurrences = 1000  # Safety limit to prevent infinite loops
    count = 0

    while current_date <= to_date and count < max_occurrences:
        occurrences.append(
            {
                "event": event,
                "occurrence_date": current_date,
            },
        )
        current_date = _calculate_next_occurrence_date(current_date, event.recurrence)
        current_date = _ensure_timezone_aware(current_date)
        count += 1

    return occurrences


def build_calendar_ics(  # noqa: C901
    from_date: datetime | None = None,
    to_date: datetime | None = None,
) -> bytes:
    """Build a global VCALENDAR feed for all public calendar events.

    The feed is:
    - View-only (no authentication, no per-user filtering)
    - In UTC (DTSTART/DTEND end with 'Z')
    - Expanded per occurrence, using generate_occurrences
    """
    now = timezone.now()
    if from_date is None:
        from_date = now
    if to_date is None:
        # Limit horizon to keep feed size reasonable
        to_date = now + relativedelta(years=2)

    cal = Calendar()
    cal.add("prodid", "-//JINDC Calendar//DOS//EN")
    cal.add("version", "2.0")

    # Only fetch events that could have occurrences in the window
    queryset = CalendarEvent.objects.select_related("topic", "section").filter(
        event_date__lte=to_date,
    )

    for event in queryset.iterator(chunk_size=200):
        occurrences = generate_occurrences(event, from_date=from_date, to_date=to_date)
        for occ in occurrences:
            occurrence_date = occ["occurrence_date"]
            # Ensure aware and convert to UTC
            if timezone.is_naive(occurrence_date):
                occurrence_date = timezone.make_aware(occurrence_date)
            dt_start_utc = occurrence_date.astimezone(UTC)
            dt_end_utc = dt_start_utc + timedelta(hours=1)

            ical_event = Event()
            ical_event.add("summary", getattr(event, "name_en", "") or "")

            description_parts: list[str] = []
            desc_en = getattr(event, "description_en", "") or ""
            desc_ar = getattr(event, "description_ar", "") or ""
            if desc_en:
                description_parts.append(desc_en)
            if desc_ar:
                description_parts.append(f"[AR] {desc_ar}")

            place_en = getattr(event, "place_en", "") or ""
            if place_en:
                description_parts.append(f"Location: {place_en}")

            description = "\n\n".join(description_parts)
            if description:
                ical_event.add("description", description)

            if place_en:
                ical_event.add("location", place_en)

            ical_event.add("dtstart", dt_start_utc)
            ical_event.add("dtend", dt_end_utc)
            ical_event.add("dtstamp", now.astimezone(UTC))

            uid = f"{event.id}-{dt_start_utc.isoformat()}@jindc"
            ical_event.add("uid", uid)

            cal.add_component(ical_event)

    return cal.to_ical()
