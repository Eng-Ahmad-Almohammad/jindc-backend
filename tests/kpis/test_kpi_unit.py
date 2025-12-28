"""Unit tests for KPI models, serializers, and filters."""

from decimal import Decimal
from unittest.mock import Mock

import pytest
from django.contrib.contenttypes.models import ContentType
from django.test import RequestFactory
from django.utils import timezone
from rest_framework import serializers

from content.models import ContentNode, Governorate, MainPage
from kpi.filters import KPIFilter
from kpi.models import KPI, KPIPlacement, KPIRefreshJob, KPIRefreshJobLog, KPIRefreshPeriod
from kpi.serializers import (
    KPICreateUpdateSerializer,
    KPIListSerializer,
    KPIPlacementSerializer,
)


@pytest.mark.django_db
def test_kpi_model_creation(kpi_data):
    """Test creating a KPI with valid data."""
    kpi = KPI.objects.create(**kpi_data)

    assert kpi.id is not None
    assert kpi.name_en == kpi_data["name_en"]
    assert kpi.name_ar == kpi_data["name_ar"]
    assert kpi.superset_chart_id == kpi_data["superset_chart_id"]
    assert kpi.refresh_period == kpi_data["refresh_period"]
    assert kpi.icon == kpi_data["icon"]
    assert kpi.unit_en == kpi_data["unit_en"]
    assert kpi.unit_ar == kpi_data["unit_ar"]
    assert kpi.created_at is not None
    assert kpi.updated_at is not None


@pytest.mark.django_db
def test_kpi_string_representation(kpi):
    """Test KPI __str__ method."""
    expected = f"{kpi.superset_chart_id} - {kpi.name_en}"
    assert str(kpi) == expected


@pytest.mark.django_db
def test_kpi_unique_superset_chart_id(kpi_data):
    """Test that superset_chart_id must be unique."""
    KPI.objects.create(**kpi_data)

    # Try to create another KPI with same superset_chart_id
    with pytest.raises(Exception):  # IntegrityError
        KPI.objects.create(**kpi_data)


@pytest.mark.django_db
def test_kpi_refresh_period_choices(kpi_data):
    """Test that refresh_period must be a valid choice."""
    kpi_data["refresh_period"] = KPIRefreshPeriod.YEAR
    kpi = KPI.objects.create(**kpi_data)
    assert kpi.refresh_period == KPIRefreshPeriod.YEAR

    kpi.refresh_period = KPIRefreshPeriod.QUARTER
    kpi.save()
    assert kpi.refresh_period == KPIRefreshPeriod.QUARTER


@pytest.mark.django_db
def test_kpi_placement_creation(kpi, main_page):
    """Test creating a KPI placement."""
    main_ct = ContentType.objects.get_for_model(MainPage)
    placement = KPIPlacement.objects.create(
        kpi=kpi,
        content_type=main_ct,
        object_id=str(main_page.id),
    )

    assert placement.id is not None
    assert placement.kpi == kpi
    assert placement.entity == main_page
    assert placement.created_at is not None


@pytest.mark.django_db
def test_kpi_placement_unique_together(kpi, main_page):
    """Test that KPI placement must be unique per entity."""
    main_ct = ContentType.objects.get_for_model(MainPage)
    KPIPlacement.objects.create(
        kpi=kpi,
        content_type=main_ct,
        object_id=str(main_page.id),
    )

    # Try to create duplicate placement
    with pytest.raises(Exception):  # IntegrityError
        KPIPlacement.objects.create(
            kpi=kpi,
            content_type=main_ct,
            object_id=str(main_page.id),
        )


@pytest.mark.django_db
def test_kpi_placement_generic_foreign_key(kpi, governorate, topic, section):
    """Test KPI placement with different entity types."""
    # Governorate placement
    gov_ct = ContentType.objects.get_for_model(Governorate)
    gov_placement = KPIPlacement.objects.create(
        kpi=kpi,
        content_type=gov_ct,
        object_id=str(governorate.id),
    )
    assert gov_placement.entity == governorate

    # Topic placement
    topic_ct = ContentType.objects.get_for_model(ContentNode)
    topic_placement = KPIPlacement.objects.create(
        kpi=kpi,
        content_type=topic_ct,
        object_id=str(topic.id),
    )
    assert topic_placement.entity == topic

    # Section placement
    section_placement = KPIPlacement.objects.create(
        kpi=kpi,
        content_type=topic_ct,
        object_id=str(section.id),
    )
    assert section_placement.entity == section


@pytest.mark.django_db
def test_kpi_refresh_job_creation():
    """Test creating a KPI refresh job."""
    job = KPIRefreshJob.objects.create(
        status="running",
        total_kpis=10,
        processed_kpis=0,
    )

    assert job.id is not None
    assert job.status == "running"
    assert job.total_kpis == 10
    assert job.started_at is not None


@pytest.mark.django_db
def test_kpi_refresh_job_log_creation(kpi_refresh_job, kpi):
    """Test creating a KPI refresh job log."""
    log = KPIRefreshJobLog.objects.create(
        job=kpi_refresh_job,
        kpi=kpi,
        status="success",
        previous_value=Decimal("900.00"),
        new_value=Decimal("1000.00"),
    )

    assert log.id is not None
    assert log.job == kpi_refresh_job
    assert log.kpi == kpi
    assert log.status == "success"
    assert log.previous_value == Decimal("900.00")
    assert log.new_value == Decimal("1000.00")


@pytest.mark.django_db
def test_kpi_list_serializer(kpi):
    """Test KPIListSerializer."""
    serializer = KPIListSerializer(kpi)
    data = serializer.data

    assert "id" in data
    assert "name_en" in data
    assert "name_ar" in data
    assert "superset_chart_id" in data
    assert "current_value" in data
    assert "previous_value" in data
    assert "icon" in data
    assert "unit_en" in data
    assert "unit_ar" in data
    assert "placements" in data


@pytest.mark.django_db
def test_kpi_placement_serializer(kpi, main_page):
    """Test KPIPlacementSerializer."""
    main_ct = ContentType.objects.get_for_model(MainPage)
    placement = KPIPlacement.objects.create(
        kpi=kpi,
        content_type=main_ct,
        object_id=str(main_page.id),
    )

    serializer = KPIPlacementSerializer(placement)
    data = serializer.data

    assert "entity_type" in data
    assert "entity_id" in data
    assert "entity_info" in data


@pytest.mark.django_db
def test_kpi_create_serializer_valid_data(kpi_data, mock_extract_kpi_value, main_page):
    """Test KPICreateUpdateSerializer with valid data."""
    kpi_data["placements"] = [{"place": "main"}]

    serializer = KPICreateUpdateSerializer(data=kpi_data)
    assert serializer.is_valid(), serializer.errors

    kpi = serializer.save()
    assert kpi.name_en == kpi_data["name_en"]
    assert kpi.superset_chart_id == kpi_data["superset_chart_id"]
    assert kpi.placements.count() == 1


@pytest.mark.django_db
def test_kpi_create_serializer_missing_required_fields():
    """Test serializer validation with missing required fields."""
    serializer = KPICreateUpdateSerializer(data={})
    assert not serializer.is_valid()
    assert "name_en" in serializer.errors
    assert "name_ar" in serializer.errors
    assert "superset_chart_id" in serializer.errors
    assert "icon" in serializer.errors


@pytest.mark.django_db
def test_kpi_create_serializer_invalid_color_format(kpi_data):
    """Test serializer validation with invalid color format."""
    kpi_data["positive_change_color"] = "invalid_color"
    kpi_data["placements"] = [{"place": "main"}]

    serializer = KPICreateUpdateSerializer(data=kpi_data)
    assert not serializer.is_valid()
    assert "positive_change_color" in serializer.errors


@pytest.mark.django_db
def test_kpi_create_serializer_empty_placements(kpi_data):
    """Test serializer validation with empty placements."""
    kpi_data["placements"] = []

    serializer = KPICreateUpdateSerializer(data=kpi_data)
    assert not serializer.is_valid()
    assert "placements" in serializer.errors


@pytest.mark.django_db
def test_kpi_create_serializer_kpi_limit_per_placement(kpi_data, main_page, mock_extract_kpi_value):
    """Test that serializer enforces 12 KPI limit per placement."""
    # Create 12 KPIs for main page
    main_ct = ContentType.objects.get_for_model(MainPage)
    for i in range(12):
        kpi = KPI.objects.create(
            superset_chart_id=str(200 + i),
            name_en=f"KPI {i}",
            name_ar=f"مؤشر {i}",
            icon="home",
        )
        KPIPlacement.objects.create(
            kpi=kpi,
            content_type=main_ct,
            object_id=str(main_page.id),
        )

    # Try to create 13th KPI
    kpi_data["placements"] = [{"place": "main"}]
    serializer = KPICreateUpdateSerializer(data=kpi_data)
    assert not serializer.is_valid()
    assert "placements" in serializer.errors


@pytest.mark.django_db
def test_kpi_filter_no_place_parameter(api_client, multiple_kpis):
    """Test KPIFilter returns all KPIs when place is not provided."""
    factory = RequestFactory()
    request = factory.get("/")
    request.query_params = {}

    filter_set = KPIFilter(request.GET, queryset=KPI.objects.all(), request=request)
    filtered_qs = filter_set.qs

    assert filtered_qs.count() == 3


@pytest.mark.django_db
def test_kpi_filter_by_main_place(api_client, kpi_with_main_placement, multiple_kpis, main_page):
    """Test KPIFilter filters by main place."""
    factory = RequestFactory()
    request = factory.get("/", {"place": "main"})
    request.query_params = request.GET

    filter_set = KPIFilter(request.GET, queryset=KPI.objects.all(), request=request)
    filtered_qs = filter_set.qs

    assert filtered_qs.count() == 1
    assert kpi_with_main_placement in filtered_qs


@pytest.mark.django_db
def test_kpi_filter_by_governorate_place(api_client, kpi_with_governorate_placement, governorate):
    """Test KPIFilter filters by governorate place."""
    factory = RequestFactory()
    request = factory.get("/", {"place": "gov", "id": str(governorate.id)})
    request.query_params = request.GET

    filter_set = KPIFilter(request.GET, queryset=KPI.objects.all(), request=request)
    filtered_qs = filter_set.qs

    assert filtered_qs.count() == 1
    assert kpi_with_governorate_placement in filtered_qs


@pytest.mark.django_db
def test_kpi_filter_by_topic_place(api_client, kpi_with_topic_placement, topic):
    """Test KPIFilter filters by topic place."""
    factory = RequestFactory()
    request = factory.get("/", {"place": "topic", "id": str(topic.id)})
    request.query_params = request.GET

    filter_set = KPIFilter(request.GET, queryset=KPI.objects.all(), request=request)
    filtered_qs = filter_set.qs

    assert filtered_qs.count() == 1
    assert kpi_with_topic_placement in filtered_qs


@pytest.mark.django_db
def test_kpi_filter_by_section_place(api_client, kpi_with_section_placement, section):
    """Test KPIFilter filters by section place."""
    factory = RequestFactory()
    request = factory.get("/", {"place": "section", "id": str(section.id)})
    request.query_params = request.GET

    filter_set = KPIFilter(request.GET, queryset=KPI.objects.all(), request=request)
    filtered_qs = filter_set.qs

    assert filtered_qs.count() == 1
    assert kpi_with_section_placement in filtered_qs


@pytest.mark.django_db
def test_kpi_filter_governorate_without_id(api_client):
    """Test KPIFilter returns empty queryset when place=gov but no id."""
    factory = RequestFactory()
    request = factory.get("/", {"place": "gov"})
    request.query_params = request.GET

    filter_set = KPIFilter(request.GET, queryset=KPI.objects.all(), request=request)
    filtered_qs = filter_set.qs

    assert filtered_qs.count() == 0


@pytest.mark.django_db
def test_kpi_filter_invalid_place(api_client):
    """Test KPIFilter returns empty queryset for invalid place."""
    factory = RequestFactory()
    request = factory.get("/", {"place": "invalid"})
    request.query_params = request.GET

    filter_set = KPIFilter(request.GET, queryset=KPI.objects.all(), request=request)
    filtered_qs = filter_set.qs

    assert filtered_qs.count() == 0

