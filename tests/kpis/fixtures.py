"""Reusable KPI-related pytest fixtures.

These fixtures were moved out of `tests/kpis/conftest.py` so other test modules
can import them via `pytest_plugins` without causing pytest plugin double-load
errors (conftest files are auto-registered as plugins by pytest).
"""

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
def governorate():
    """Create and return a Governorate instance."""
    return Governorate.objects.create(
        name_en="Test Governorate",
        name_ar="محافظة الاختبار",
    )


@pytest.fixture
def content_node_topic():
    """Create and return a topic ContentNode."""
    return ContentNode.objects.create(
        name_en="Topic",
        name_ar="موضوع",
        description_en="Topic description",
        description_ar="وصف الموضوع",
        type="topic",
        parent=None,
        metadata={},
    )


@pytest.fixture
def content_node_section(content_node_topic):
    """Create and return a section ContentNode under a topic."""
    return ContentNode.objects.create(
        name_en="Section",
        name_ar="قسم",
        description_en="Section description",
        description_ar="وصف القسم",
        type="section",
        parent=content_node_topic,
        metadata={},
    )


@pytest.fixture
def content_node_folder(content_node_section):
    """Create and return a folder ContentNode under a section."""
    return ContentNode.objects.create(
        name_en="Folder",
        name_ar="مجلد",
        description_en="Folder description",
        description_ar="وصف المجلد",
        type="folder",
        parent=content_node_section,
        metadata={},
    )


@pytest.fixture
def kpi_placement(kpi, main_page):
    """Create and return a KPIPlacement instance."""
    return KPIPlacement.objects.create(
        kpi=kpi,
        main_page=main_page,
    )


@pytest.fixture
def content_type_kpi():
    """Return the ContentType for KPI."""
    return ContentType.objects.get_for_model(KPI)


@pytest.fixture
def mock_superset_client_manager():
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
        name_ar="مدير مؤشرات الأداء",
        description="Can manage KPIs",
        is_active=True,
    )

    # Get or create KPI permissions
    permission_codes = [
        "kpi.kpi.read_kpi",
        "kpi.kpi.write_kpi",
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


@pytest.fixture
def mock_kpi_refresh_task():
    """Mock KPI refresh task."""
    with patch("kpi.tasks.refresh_kpi_data") as mock_task:
        mock_task.delay = MagicMock(return_value=None)
        yield mock_task
