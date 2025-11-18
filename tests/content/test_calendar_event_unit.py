from datetime import date

import pytest

from content.models import CalendarEvent


@pytest.mark.django_db
def test_calendar_event_str(topic):
    """CalendarEvent __str__ should include name and date."""
    event = CalendarEvent.objects.create(
        name_en="Launch",
        name_ar="إطلاق",
        description_en="",
        description_ar="",
        date=date(2025, 1, 1),
        node=topic,
    )

    assert str(event) == "Launch - 2025-01-01"
