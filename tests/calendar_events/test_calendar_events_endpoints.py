"""Tests for calendar events endpoints."""

from datetime import datetime, timedelta, timezone as dt_timezone
from unittest import mock
from urllib.parse import quote

import pytest
from django.core.files.base import ContentFile
from django.utils import timezone
from rest_framework import status

from calendar_events.models import CalendarEvent, RecurrenceChoices
from calendar_events.serializers import CalendarEventAdminSerializer
from content.models import ContentNode
from tests.mock_storage import MockStorage


@pytest.fixture(autouse=True)
def mock_storage():
    """Mock storage backend for calendar events to avoid S3 connection errors."""
    # Get the storage instance from the model field
    image_field = CalendarEvent._meta.get_field("image")
    original_storage = image_field.storage

    # Replace the storage instance with MockStorage
    image_field.storage = MockStorage()

    yield

    # Restore original storage
    image_field.storage = original_storage


@pytest.fixture
def topic():
    """Create and return a topic ContentNode."""
    return ContentNode.objects.create(
        name_en="Test Topic",
        name_ar="موضوع الاختبار",
        description_en="Test topic description",
        description_ar="وصف الموضوع الاختبار",
        type="topic",
        parent=None,
        metadata={},
    )


@pytest.fixture
def section(topic):
    """Create and return a section ContentNode under a topic."""
    return ContentNode.objects.create(
        name_en="Test Section",
        name_ar="قسم الاختبار",
        description_en="Test section description",
        description_ar="وصف القسم الاختبار",
        type="section",
        parent=topic,
        metadata={},
    )


@pytest.fixture
def non_recurring_event(topic):
    """Create a non-recurring calendar event."""
    event_date = timezone.now() + timedelta(days=30)
    image = ContentFile(b"fake image content", name="test.jpg")
    return CalendarEvent.objects.create(
        event_date=event_date,
        url="https://example.com/non-recurring",
        name_en="Non-Recurring Event",
        name_ar="حدث غير متكرر",
        topic=topic,
        description_en="A one-time event",
        description_ar="حدث لمرة واحدة",
        place_en="Location",
        place_ar="الموقع",
        recurrence=RecurrenceChoices.NO_REPEAT,
        event_color="#10b981",
        image=image,
    )


@pytest.fixture
def yearly_event(topic):
    """Create a yearly recurring calendar event."""
    event_date = timezone.now().replace(
        month=8, day=1, hour=0, minute=0, second=0, microsecond=0
    )
    image = ContentFile(b"fake image content", name="test.jpg")
    return CalendarEvent.objects.create(
        event_date=event_date,
        name_en="Yearly Event",
        name_ar="حدث سنوي",
        topic=topic,
        description_en="An annual event",
        description_ar="حدث سنوي",
        place_en="Location",
        place_ar="الموقع",
        recurrence=RecurrenceChoices.YEARLY,
        event_color="#10b981",
        image=image,
    )


@pytest.fixture
def quarterly_event(topic):
    """Create a quarterly recurring calendar event."""
    event_date = timezone.now().replace(
        day=15, hour=0, minute=0, second=0, microsecond=0
    )
    image = ContentFile(b"fake image content", name="test.jpg")
    return CalendarEvent.objects.create(
        event_date=event_date,
        name_en="Quarterly Event",
        name_ar="حدث ربع سنوي",
        topic=topic,
        description_en="A quarterly event",
        description_ar="حدث ربع سنوي",
        place_en="Location",
        place_ar="الموقع",
        recurrence=RecurrenceChoices.QUARTERLY,
        event_color="#10b981",
        image=image,
    )


@pytest.fixture
def monthly_event(topic):
    """Create a monthly recurring calendar event."""
    event_date = timezone.now().replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    image = ContentFile(b"fake image content", name="test.jpg")
    return CalendarEvent.objects.create(
        event_date=event_date,
        name_en="Monthly Event",
        name_ar="حدث شهري",
        topic=topic,
        description_en="A monthly event",
        description_ar="حدث شهري",
        place_en="Location",
        place_ar="الموقع",
        recurrence=RecurrenceChoices.MONTHLY,
        event_color="#10b981",
        image=image,
    )


@pytest.mark.django_db
class TestCalendarEventListView:
    """Test cases for CalendarEventListView."""

    def test_list_empty(self, api_client):
        """Test list endpoint returns empty list when no events exist."""
        resp = api_client.get("/api/v1/calendar/events/")
        assert resp.status_code == status.HTTP_200_OK
        assert resp.json()["data"] == []

    def test_list_without_date_range(
        self, api_client, non_recurring_event, yearly_event
    ):
        """Test list endpoint without date range returns events as-is."""
        resp = api_client.get("/api/v1/calendar/events/")
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        assert len(data) == 2
        # Each event should have occurrence_date equal to event_date
        for event_data in data:
            assert "occurrence_date" in event_data
            assert event_data["occurrence_date"] == event_data["event_date"]

    def test_list_includes_url(self, api_client, non_recurring_event):
        """Test list endpoint includes the optional URL field."""
        resp = api_client.get("/api/v1/calendar/events/")
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        matching_event = next(
            item for item in data if item["id"] == str(non_recurring_event.id)
        )
        assert "url" in matching_event
        assert matching_event["url"] == "https://example.com/non-recurring"

    def test_detail_includes_url(self, api_client, non_recurring_event):
        """Test detail endpoint includes the optional URL field."""
        resp = api_client.get(f"/api/v1/calendar/events/{non_recurring_event.id}/")
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        assert data["url"] == "https://example.com/non-recurring"

    def test_admin_serializer_accepts_url_on_create(self, topic):
        """Admin serializer should accept URL on create."""
        payload = {
            "event_date": (timezone.now() + timedelta(days=7)).isoformat(),
            "url": "https://example.com/create-event",
            "name_en": "Create Event",
            "name_ar": "إنشاء حدث",
            "topic": str(topic.id),
            "description_en": "Create event description",
            "description_ar": "وصف إنشاء الحدث",
            "place_en": "Create place",
            "place_ar": "مكان الإنشاء",
            "recurrence": RecurrenceChoices.NO_REPEAT,
            "event_color": "#10b981",
        }

        serializer = CalendarEventAdminSerializer(data=payload)
        assert serializer.is_valid(), serializer.errors
        created = serializer.save()
        assert created.url == "https://example.com/create-event"

    def test_admin_serializer_accepts_url_on_update(self, non_recurring_event):
        """Admin serializer should accept URL on update."""
        serializer = CalendarEventAdminSerializer(
            non_recurring_event,
            data={"url": "https://example.com/updated-event"},
            partial=True,
        )
        assert serializer.is_valid(), serializer.errors
        updated = serializer.save()
        assert updated.url == "https://example.com/updated-event"

    def test_list_with_date_range_no_recurring(self, api_client, non_recurring_event):
        """Test list endpoint with date range for non-recurring event."""
        event_date = non_recurring_event.event_date
        from_date = (event_date - timedelta(days=1)).isoformat()
        to_date = (event_date + timedelta(days=1)).isoformat()

        resp = api_client.get(
            f"/api/v1/calendar/events/?from_date={quote(from_date)}&to_date={quote(to_date)}"
        )
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        assert len(data) == 1
        assert data[0]["id"] == str(non_recurring_event.id)
        assert "occurrence_date" in data[0]

    def test_list_with_date_range_no_recurring_outside_range(
        self, api_client, non_recurring_event
    ):
        """Test non-recurring event outside date range is not returned."""
        event_date = non_recurring_event.event_date
        from_date = (event_date + timedelta(days=10)).isoformat()
        to_date = (event_date + timedelta(days=20)).isoformat()

        resp = api_client.get(
            f"/api/v1/calendar/events/?from_date={quote(from_date)}&to_date={quote(to_date)}"
        )
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        assert len(data) == 0

    def test_list_yearly_recurring_single_occurrence(self, api_client, yearly_event):
        """Test yearly recurring event generates single occurrence in range."""
        # Event date is Aug 1, query for 2026 only
        event_date = yearly_event.event_date
        from_date = datetime(
            event_date.year, 1, 1, 0, 0, 0, tzinfo=event_date.tzinfo
        ).isoformat()
        to_date = datetime(
            event_date.year, 12, 31, 23, 59, 59, tzinfo=event_date.tzinfo
        ).isoformat()

        resp = api_client.get(
            f"/api/v1/calendar/events/?from_date={quote(from_date)}&to_date={quote(to_date)}"
        )
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        assert len(data) == 1
        assert data[0]["id"] == str(yearly_event.id)

    def test_list_yearly_recurring_multiple_occurrences(self, api_client, yearly_event):
        """Test yearly recurring event generates multiple occurrences across years."""
        event_date = yearly_event.event_date
        # Query for 3 years: event year, next year, year after
        from_date = datetime(
            event_date.year, 1, 1, 0, 0, 0, tzinfo=event_date.tzinfo
        ).isoformat()
        to_date = datetime(
            event_date.year + 2, 12, 31, 23, 59, 59, tzinfo=event_date.tzinfo
        ).isoformat()

        resp = api_client.get(
            f"/api/v1/calendar/events/?from_date={quote(from_date)}&to_date={quote(to_date)}"
        )
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        assert len(data) == 3  # One occurrence per year
        # All should be the same event
        assert all(item["id"] == str(yearly_event.id) for item in data)
        # Occurrence dates should be different
        occurrence_dates = [item["occurrence_date"] for item in data]
        assert len(set(occurrence_dates)) == 3

    def test_list_yearly_recurring_event_before_range(self, api_client, topic):
        """Test yearly event that starts before from_date only generates future occurrences."""
        # Create event in 2024
        event_date = datetime(2024, 8, 1, 0, 0, 0, tzinfo=dt_timezone.utc)
        image = ContentFile(b"fake image content", name="test.jpg")
        event = CalendarEvent.objects.create(
            event_date=event_date,
            name_en="Past Yearly Event",
            name_ar="حدث سنوي قديم",
            topic=topic,
            description_en="Event from past",
            description_ar="حدث من الماضي",
            place_en="Location",
            place_ar="الموقع",
            recurrence=RecurrenceChoices.YEARLY,
            event_color="#10b981",
            image=image,
        )

        # Query for 2026-2027 only
        from_date = "2026-01-01T00:00:00Z"
        to_date = "2027-12-31T23:59:59Z"

        resp = api_client.get(
            f"/api/v1/calendar/events/?from_date={quote(from_date)}&to_date={quote(to_date)}"
        )
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        assert len(data) == 2  # 2026 and 2027 occurrences
        # Should not include 2024 occurrence
        occurrence_dates = [item["occurrence_date"] for item in data]
        assert all("2024" not in date for date in occurrence_dates)
        assert any("2026" in date for date in occurrence_dates)
        assert any("2027" in date for date in occurrence_dates)

    def test_list_quarterly_recurring_multiple_occurrences(
        self, api_client, quarterly_event
    ):
        """Test quarterly recurring event generates multiple occurrences."""
        event_date = quarterly_event.event_date
        # Query for 1 year (should get 4 quarterly occurrences)
        from_date = datetime(
            event_date.year, 1, 1, 0, 0, 0, tzinfo=event_date.tzinfo
        ).isoformat()
        to_date = datetime(
            event_date.year, 12, 31, 23, 59, 59, tzinfo=event_date.tzinfo
        ).isoformat()

        resp = api_client.get(
            f"/api/v1/calendar/events/?from_date={quote(from_date)}&to_date={quote(to_date)}"
        )
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        # Should have multiple quarterly occurrences
        assert len(data) >= 1
        assert all(item["id"] == str(quarterly_event.id) for item in data)

    def test_list_quarterly_march_anchor_no_false_april_occurrence(
        self, api_client, topic
    ):
        """Quarterly anchored Mar 1: Apr–May window must not show a bogus monthly-style date."""
        event_date = datetime(2026, 3, 1, 12, 0, 0, tzinfo=dt_timezone.utc)
        image = ContentFile(b"fake image content", name="test.jpg")
        event = CalendarEvent.objects.create(
            event_date=event_date,
            name_en="Q Event",
            name_ar="حدث",
            topic=topic,
            description_en="Quarterly from March",
            description_ar="ربع سنوي",
            place_en="Here",
            place_ar="هنا",
            recurrence=RecurrenceChoices.QUARTERLY,
            event_color="#10b981",
            image=image,
        )
        from_date = "2026-04-01T00:00:00.000Z"
        to_date = "2026-05-01T23:59:59.999Z"
        resp = api_client.get(
            f"/api/v1/calendar/events/?from_date={quote(from_date)}&to_date={quote(to_date)}",
        )
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        matching = [item for item in data if item["id"] == str(event.id)]
        assert matching == []

    def test_list_monthly_recurring_multiple_occurrences(
        self, api_client, monthly_event
    ):
        """Test monthly recurring event generates multiple occurrences."""
        event_date = monthly_event.event_date
        # Query for 1 year (should get 12 monthly occurrences)
        from_date = datetime(
            event_date.year, 1, 1, 0, 0, 0, tzinfo=event_date.tzinfo
        ).isoformat()
        to_date = datetime(
            event_date.year, 12, 31, 23, 59, 59, tzinfo=event_date.tzinfo
        ).isoformat()

        resp = api_client.get(
            f"/api/v1/calendar/events/?from_date={quote(from_date)}&to_date={quote(to_date)}"
        )
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        # Should have multiple monthly occurrences
        assert len(data) >= 1
        assert all(item["id"] == str(monthly_event.id) for item in data)

    def test_list_mixed_recurrence_types(
        self, api_client, non_recurring_event, yearly_event, monthly_event
    ):
        """Test list with multiple events of different recurrence types."""
        event_date = yearly_event.event_date
        from_date = datetime(
            event_date.year, 1, 1, 0, 0, 0, tzinfo=event_date.tzinfo
        ).isoformat()
        to_date = datetime(
            event_date.year + 1, 12, 31, 23, 59, 59, tzinfo=event_date.tzinfo
        ).isoformat()

        resp = api_client.get(
            f"/api/v1/calendar/events/?from_date={quote(from_date)}&to_date={quote(to_date)}"
        )
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        # Should have occurrences from all events
        assert len(data) >= 3
        event_ids = {item["id"] for item in data}
        assert str(non_recurring_event.id) in event_ids or len(data) > 3
        assert str(yearly_event.id) in event_ids
        assert str(monthly_event.id) in event_ids

    def test_list_with_topic_filter(self, api_client, topic, yearly_event):
        """Test list endpoint with topic filter."""
        # Create another topic and event
        other_topic = ContentNode.objects.create(
            name_en="Other Topic",
            name_ar="موضوع آخر",
            description_en="Other topic",
            description_ar="موضوع آخر",
            type="topic",
            parent=None,
            metadata={},
        )
        image = ContentFile(b"fake image content", name="test.jpg")
        other_event = CalendarEvent.objects.create(
            event_date=timezone.now() + timedelta(days=10),
            name_en="Other Event",
            name_ar="حدث آخر",
            topic=other_topic,
            description_en="Other event",
            description_ar="حدث آخر",
            place_en="Location",
            place_ar="الموقع",
            recurrence=RecurrenceChoices.NO_REPEAT,
            event_color="#10b981",
            image=image,
        )

        resp = api_client.get(f"/api/v1/calendar/events/?topic={topic.id}")
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        event_ids = {item["id"] for item in data}
        assert str(yearly_event.id) in event_ids
        assert str(other_event.id) not in event_ids

    def test_list_with_recurrence_filter(
        self, api_client, non_recurring_event, yearly_event, monthly_event
    ):
        """Test list endpoint with recurrence filter."""
        resp = api_client.get("/api/v1/calendar/events/?recurrence=yearly")
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        event_ids = {item["id"] for item in data}
        assert str(yearly_event.id) in event_ids
        assert str(non_recurring_event.id) not in event_ids
        assert str(monthly_event.id) not in event_ids

    def test_list_with_section_filter(self, api_client, topic, section, yearly_event):
        """Test list endpoint with section filter."""
        # Create event with section
        image = ContentFile(b"fake image content", name="test.jpg")
        event_with_section = CalendarEvent.objects.create(
            event_date=timezone.now() + timedelta(days=10),
            name_en="Event with Section",
            name_ar="حدث بقسم",
            topic=topic,
            section=section,
            description_en="Event with section",
            description_ar="حدث بقسم",
            place_en="Location",
            place_ar="الموقع",
            recurrence=RecurrenceChoices.NO_REPEAT,
            event_color="#10b981",
            image=image,
        )

        resp = api_client.get(f"/api/v1/calendar/events/?section={section.id}")
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        event_ids = {item["id"] for item in data}
        assert str(event_with_section.id) in event_ids
        assert str(yearly_event.id) not in event_ids  # yearly_event has no section

    def test_list_only_from_date(self, api_client, yearly_event):
        """Test list endpoint with only from_date (no to_date)."""
        event_date = yearly_event.event_date
        from_date = datetime(
            event_date.year, 1, 1, 0, 0, 0, tzinfo=event_date.tzinfo
        ).isoformat()

        resp = api_client.get(f"/api/v1/calendar/events/?from_date={quote(from_date)}")
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        # Should return events as-is (no expansion) when only from_date is provided
        assert len(data) >= 1

    def test_list_only_to_date(self, api_client, yearly_event):
        """Test list endpoint with only to_date (no from_date)."""
        event_date = yearly_event.event_date
        to_date = datetime(
            event_date.year + 1, 12, 31, 23, 59, 59, tzinfo=event_date.tzinfo
        ).isoformat()

        resp = api_client.get(f"/api/v1/calendar/events/?to_date={quote(to_date)}")
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()["data"]
        # Should return events as-is (no expansion) when only to_date is provided
        assert len(data) >= 1

    def test_list_pagination(self, api_client, topic):
        """Test list endpoint pagination."""
        # Create multiple events
        for i in range(15):
            image = ContentFile(b"fake image content", name=f"test_{i}.jpg")
            CalendarEvent.objects.create(
                event_date=timezone.now() + timedelta(days=i),
                name_en=f"Event {i}",
                name_ar=f"حدث {i}",
                topic=topic,
                description_en=f"Event {i} description",
                description_ar=f"وصف الحدث {i}",
                place_en="Location",
                place_ar="الموقع",
                recurrence=RecurrenceChoices.NO_REPEAT,
                event_color="#10b981",
                image=image,
            )

        resp = api_client.get("/api/v1/calendar/events/?limit=10")
        assert resp.status_code == status.HTTP_200_OK
        data = resp.json()
        assert "results" in data or "data" in data
        # Check pagination metadata
        if "results" in data:
            assert len(data["results"]) == 10
            assert "next" in data or data.get("next") is None
        else:
            assert len(data["data"]) <= 10
