"""Fixtures specific to KPI app tests."""

from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone

from content.models import ContentNode, Governorate, MainPage, Region
from identity.models import IdentityProviderAccount, Permission, ProvidersChoices, Role, RolePermission, User, UserRole
from kpi.models import KPI, KPIPlacement, KPIRefreshJob, KPIRefreshJobLog, KPIRefreshPeriod


@pytest.fixture
def kpi_data():
    """Return valid data for creating a KPI."""
    return {
        "name_en": "Test KPI",
        "name_ar": "مؤشر الاختبار",
        "description_en": "Test KPI description",
        "description_ar": "وصف مؤشر الاختبار",
        "superset_chart_id": "123",
        "refresh_period": KPIRefreshPeriod.YEAR,
        "positive_change_color": "#10b981",
        "negative_change_color": "#ef4444",
        "icon": "home",
        "unit_en": "people",
        "unit_ar": "أشخاص",
    }


@pytest.fixture
def kpi(kpi_data):
    """Create and return a KPI instance."""
    return KPI.objects.create(
        current_value=Decimal("1000.00"),
        previous_value=Decimal("900.00"),
        last_snapshot_date=timezone.now(),
        **kpi_data,
    )


@pytest.fixture
def multiple_kpis(kpi_data):
    """Create and return multiple KPI instances."""
    kpis = []
    for i in range(3):
        kpi_data_copy = {
            k: v
            for k, v in kpi_data.items()
            if k not in ["superset_chart_id", "name_en", "name_ar", "icon"]
        }
        kpi = KPI.objects.create(
            superset_chart_id=str(100 + i),
            name_en=f"KPI {i + 1}",
            name_ar=f"مؤشر {i + 1}",
            icon="home",
            current_value=Decimal(f"{1000 + i * 100}.00"),
            **kpi_data_copy,
        )
        kpis.append(kpi)
    return kpis


@pytest.fixture
def main_page():
    """Create and return a MainPage instance."""
    return MainPage.objects.create()


@pytest.fixture
def region():
    """Create and return a Region instance."""
    return Region.objects.create(
        name_en="Central Region",
        name_ar="المنطقة الوسطى",
    )


@pytest.fixture
def governorate(region):
    """Create and return a Governorate instance."""
    return Governorate.objects.create(
        name_en="Amman",
        name_ar="عمان",
        code="AM",
        region=region,
    )


@pytest.fixture
def topic():
    """Create and return a ContentNode topic instance."""
    return ContentNode.objects.create(
        name_en="Test Topic",
        name_ar="موضوع الاختبار",
        type="topic",
        parent=None,
    )


@pytest.fixture
def section(topic):
    """Create and return a ContentNode section instance."""
    return ContentNode.objects.create(
        name_en="Test Section",
        name_ar="قسم الاختبار",
        type="section",
        parent=topic,
    )


@pytest.fixture
def kpi_with_main_placement(kpi, main_page):
    """Create a KPI with a main page placement."""
    main_ct = ContentType.objects.get_for_model(MainPage)
    KPIPlacement.objects.create(
        kpi=kpi,
        content_type=main_ct,
        object_id=str(main_page.id),
    )
    return kpi


@pytest.fixture
def kpi_with_governorate_placement(kpi, governorate):
    """Create a KPI with a governorate placement."""
    gov_ct = ContentType.objects.get_for_model(Governorate)
    KPIPlacement.objects.create(
        kpi=kpi,
        content_type=gov_ct,
        object_id=str(governorate.id),
    )
    return kpi


@pytest.fixture
def kpi_with_topic_placement(kpi, topic):
    """Create a KPI with a topic placement."""
    topic_ct = ContentType.objects.get_for_model(ContentNode)
    KPIPlacement.objects.create(
        kpi=kpi,
        content_type=topic_ct,
        object_id=str(topic.id),
    )
    return kpi


@pytest.fixture
def kpi_with_section_placement(kpi, section):
    """Create a KPI with a section placement."""
    section_ct = ContentType.objects.get_for_model(ContentNode)
    KPIPlacement.objects.create(
        kpi=kpi,
        content_type=section_ct,
        object_id=str(section.id),
    )
    return kpi


@pytest.fixture
def placement_data_main(main_page):
    """Return placement data for main page."""
    return {
        "place": "main",
    }


@pytest.fixture
def placement_data_governorate(governorate):
    """Return placement data for governorate."""
    return {
        "place": "gov",
        "id": str(governorate.id),
    }


@pytest.fixture
def placement_data_topic(topic):
    """Return placement data for topic."""
    return {
        "place": "topic",
        "id": str(topic.id),
    }


@pytest.fixture
def placement_data_section(section):
    """Return placement data for section."""
    return {
        "place": "section",
        "id": str(section.id),
    }


@pytest.fixture
def mock_superset_chart_response():
    """Mock Superset chart response."""
    return {
        "id": 123,
        "slice_name": "Test Chart",
        "viz_type": "big_number_total",
        "query_context": '{"datasource": {"id": 1, "type": "table"}, "queries": [{"metrics": ["count"]}]}',
    }


@pytest.fixture
def mock_superset_chart_data_response():
    """Mock Superset chart data response."""
    return {
        "result": [
            {
                "data": [{"count": 1000}],
            },
        ],
    }


@pytest.fixture
def mock_superset_list_charts_response():
    """Mock Superset list charts response."""
    return {
        "count": 2,
        "result": [
            {
                "id": 123,
                "slice_name": "Test Chart 1",
                "viz_type": "big_number_total",
            },
            {
                "id": 124,
                "slice_name": "Test Chart 2",
                "viz_type": "big_number_total",
            },
        ],
    }


@pytest.fixture
def mock_extract_kpi_value():
    """Mock the _extract_kpi_value_from_chart function."""
    with patch("kpi.serializers._extract_kpi_value_from_chart") as mock:
        mock.return_value = Decimal("1000.00")
        yield mock


@pytest.fixture
def mock_superset_client():
    """Mock SupersetClientManager methods."""
    with patch("kpi.serializers.SupersetClientManager") as mock:
        # Mock get_chart_by_id
        mock.get_chart_by_id.return_value = {
            "id": 123,
            "slice_name": "Test Chart",
            "viz_type": "big_number_total",
            "query_context": '{"datasource": {"id": 1, "type": "table"}, "queries": [{"metrics": ["count"]}]}',
        }
        # Mock get_chart_data
        mock.get_chart_data.return_value = {
            "result": [
                {
                    "data": [{"count": 1000}],
                },
            ],
        }
        yield mock


@pytest.fixture
def kpi_refresh_job():
    """Create and return a KPI refresh job instance."""
    return KPIRefreshJob.objects.create(
        status="running",
        total_kpis=5,
        processed_kpis=0,
        successful_kpis=0,
        failed_kpis=0,
        skipped_kpis=0,
    )


@pytest.fixture
def kpi_refresh_job_log(kpi_refresh_job, kpi):
    """Create and return a KPI refresh job log instance."""
    return KPIRefreshJobLog.objects.create(
        job=kpi_refresh_job,
        kpi=kpi,
        status="success",
        previous_value=Decimal("900.00"),
        new_value=Decimal("1000.00"),
        processing_time_seconds=0.5,
    )


@pytest.fixture
def user_with_kpi_permissions():
    """Create a user with all KPI permissions."""
    user = User.objects.create_user(
        email="kpi_admin@example.com",
        password="testpass123",
        full_name="KPI Admin",
        is_active=True,
    )

    # Create identity account with EMPLOYEE context
    IdentityProviderAccount.objects.create(
        user=user,
        provider=ProvidersChoices.LOCAL,
        allows_employee_context=True,
        allows_citizen_context=False,
        is_active=True,
    )

    # Create role and permissions
    role = Role.objects.create(
        name="KPI Manager",
        description="Can manage KPIs",
        is_active=True,
    )

    # Get or create KPI permissions
    permission_codes = [
        "kpi.kpi.list_kpis",
        "kpi.kpi.create_kpi",
        "kpi.kpi.view_kpi",
        "kpi.kpi.update_kpi",
        "kpi.kpi.delete_kpi",
    ]

    for code in permission_codes:
        permission, _ = Permission.objects.get_or_create(
            code=code,
            defaults={
                "description_en": f"Permission to {code}",
                "description_ar": f"صلاحية {code}",
            },
        )
        RolePermission.objects.create(role=role, permission=permission)

    # Assign role to user
    UserRole.objects.create(user=user, role=role)

    return user


@pytest.fixture
def authenticated_api_client(api_client, user_with_kpi_permissions):
    """Return an authenticated API client with KPI permissions."""
    api_client.force_authenticate(user=user_with_kpi_permissions)
    return api_client
