"""Reusable pytest fixtures for applications (Directorate, Department) tests."""

import pytest

from applications.models import Department, Directorate
from identity.models import IdentityProviderAccount, Permission, ProvidersChoices, Role, RolePermission, User, UserRole


@pytest.fixture
def directorate_data():
    """Return valid data for creating a directorate."""
    return {
        "name_ar": "الإدارة المالية",
        "name_en": "Finance Directorate",
    }


@pytest.fixture
def directorate(directorate_data):
    """Create and return an active directorate."""
    return Directorate.objects.create(is_active=True, **directorate_data)


@pytest.fixture
def directorate_inactive(directorate_data):
    """Create and return an inactive directorate (different name to avoid unique)."""
    return Directorate.objects.create(
        name_ar=f"{directorate_data['name_ar']} 2",
        name_en="HR Directorate",
        is_active=False,
    )


@pytest.fixture
def multiple_directorates():
    """Create and return multiple directorates (mixed active/inactive) for filter tests."""
    Directorate.objects.create(
        name_ar="إدارة أ",
        name_en="Directorate A",
        is_active=True,
    )
    Directorate.objects.create(
        name_ar="إدارة ب",
        name_en="Directorate B",
        is_active=True,
    )
    Directorate.objects.create(
        name_ar="إدارة ج",
        name_en="Finance Unit",
        is_active=False,
    )
    return list(Directorate.objects.all().order_by("name_en"))


@pytest.fixture
def department_data(directorate):
    """Return valid data for creating a department under the given directorate."""
    return {
        "directorate": directorate,
        "name_ar": "قسم المحاسبة",
        "name_en": "Accounting Department",
    }


@pytest.fixture
def department(department_data):
    """Create and return an active department."""
    return Department.objects.create(is_active=True, **department_data)


@pytest.fixture
def department_inactive(directorate):
    """Create and return an inactive department."""
    return Department.objects.create(
        directorate=directorate,
        name_ar="قسم مغلق",
        name_en="Closed Department",
        is_active=False,
    )


@pytest.fixture
def multiple_departments(directorate):
    """Create multiple departments under one directorate for filter tests."""
    dept1 = Department.objects.create(
        directorate=directorate,
        name_ar="قسم ١",
        name_en="Department One",
        is_active=True,
    )
    dept2 = Department.objects.create(
        directorate=directorate,
        name_ar="قسم ٢",
        name_en="Department Two",
        is_active=True,
    )
    dept3 = Department.objects.create(
        directorate=directorate,
        name_ar="قسم المالية",
        name_en="Finance Dept",
        is_active=False,
    )
    return [dept1, dept2, dept3]


# ---- Auth for admin integration tests ----

APPLICATIONS_PERMISSION_CODES = [
    "applications.directorate.read_directorate",
    "applications.directorate.write_directorate",
    "applications.department.read_department",
    "applications.department.write_department",
]


@pytest.fixture
def user_with_directorate_department_permissions():
    """Create a user with EMPLOYEE context and directorate/department read+write permissions."""
    user = User.objects.create_user(
        email="applications_admin@example.com",
        password="testpass123",
        full_name="Applications Admin",
        is_active=True,
    )
    IdentityProviderAccount.objects.create(
        user=user,
        provider=ProvidersChoices.LOCAL,
        allows_employee_context=True,
        allows_citizen_context=False,
        is_active=True,
    )
    role = Role.objects.create(
        name="Directorate Department Manager",
        name_ar="مدير المديريات والأقسام",
        description="Can manage directorates and departments",
        is_active=True,
    )
    for code in APPLICATIONS_PERMISSION_CODES:
        permission, _ = Permission.objects.get_or_create(
            code=code,
            defaults={
                "description_en": f"Permission {code}",
                "description_ar": f"صلاحية {code}",
            },
        )
        RolePermission.objects.create(role=role, permission=permission)
    UserRole.objects.create(user=user, role=role)
    return user


@pytest.fixture
def admin_api_client(api_client, user_with_directorate_department_permissions):
    """API client authenticated as admin user with directorate/department permissions."""
    api_client.force_authenticate(user=user_with_directorate_department_permissions)
    return api_client
