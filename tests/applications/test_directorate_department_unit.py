"""Unit tests for Directorate and Department models and filters.

Serializer and view behaviour are covered by integration tests in
test_directorate_department_integration.py. Scenarios aligned with
api-docs/applications/DIRECTORATE_DEPARTMENT_USER_SCENARIOS.md.
"""

import pytest
from django.db import IntegrityError
from django.test import RequestFactory

from applications.filters import DepartmentAdminFilter, DepartmentFilter, DirectorateFilter
from applications.models import Department, Directorate
from applications.serializers import DirectorateSerializer

# ---- Model: Directorate ----


@pytest.mark.django_db
def test_directorate_model_creation(directorate_data):
    """Test creating a directorate with valid data (scenario: create directorate)."""
    d = Directorate.objects.create(is_active=True, **directorate_data)
    assert d.id is not None
    assert d.name_en == directorate_data["name_en"]
    assert d.name_ar == directorate_data["name_ar"]
    assert d.is_active is True
    assert d.created_at is not None
    assert d.updated_at is not None


@pytest.mark.django_db
def test_directorate_string_representation(directorate):
    """Test Directorate __str__."""
    assert str(directorate) == directorate.name_en


@pytest.mark.django_db
def test_directorate_unique_name_en(directorate_data):
    """Test that directorate name_en must be unique globally (scenario: duplicate name_en → 400/500)."""
    Directorate.objects.create(is_active=True, **directorate_data)
    with pytest.raises(IntegrityError):
        Directorate.objects.create(
            name_ar="اسم آخر",
            name_en=directorate_data["name_en"],
            is_active=True,
        )


@pytest.mark.django_db
def test_directorate_unique_name_ar(directorate_data):
    """Test that directorate name_ar must be unique globally."""
    Directorate.objects.create(is_active=True, **directorate_data)
    with pytest.raises(IntegrityError):
        Directorate.objects.create(
            name_ar=directorate_data["name_ar"],
            name_en="Other Name",
            is_active=True,
        )


# ---- Model: Department ----


@pytest.mark.django_db
def test_department_model_creation(department_data):
    """Test creating a department with valid data (scenario: create department, active directorate)."""
    dept = Department.objects.create(is_active=True, **department_data)
    assert dept.id is not None
    assert dept.directorate == department_data["directorate"]
    assert dept.name_en == department_data["name_en"]
    assert dept.name_ar == department_data["name_ar"]
    assert dept.is_active is True


@pytest.mark.django_db
def test_department_string_representation(department):
    """Test Department __str__."""
    assert str(department) == department.name_en


@pytest.mark.django_db
def test_department_unique_name_en_per_directorate(directorate):
    """Test that (directorate, name_en) must be unique (scenario: duplicate name_en in same directorate)."""
    Department.objects.create(
        directorate=directorate,
        name_ar="قسم أ",
        name_en="Accounting",
        is_active=True,
    )
    with pytest.raises(IntegrityError):
        Department.objects.create(
            directorate=directorate,
            name_ar="قسم ب",
            name_en="Accounting",
            is_active=True,
        )


@pytest.mark.django_db
def test_department_unique_name_ar_per_directorate(directorate):
    """Test that (directorate, name_ar) must be unique."""
    Department.objects.create(
        directorate=directorate,
        name_ar="قسم المحاسبة",
        name_en="Accounting",
        is_active=True,
    )
    with pytest.raises(IntegrityError):
        Department.objects.create(
            directorate=directorate,
            name_ar="قسم المحاسبة",
            name_en="Other",
            is_active=True,
        )


@pytest.mark.django_db
def test_department_same_name_en_different_directorate(
    directorate, directorate_inactive
):
    """Same name_en in different directorates is allowed."""
    Department.objects.create(
        directorate=directorate,
        name_ar="قسم أ",
        name_en="Support",
        is_active=True,
    )
    dept2 = Department.objects.create(
        directorate=directorate_inactive,
        name_ar="قسم ب",
        name_en="Support",
        is_active=True,
    )
    assert dept2.name_en == "Support"


# ---- View: Directorate update cascade (unit test for perform_update) ----


@pytest.mark.django_db
def test_directorate_reactivate_cascades_to_departments(directorate):
    """Test that reactivating a directorate (PATCH is_active=true) reactivates all child departments (scenario: cascade reactivation)."""
    from applications.views import DirectorateDetailView

    dept1 = Department.objects.create(
        directorate=directorate,
        name_ar="قسم ١",
        name_en="Dept One",
        is_active=True,
    )
    dept2 = Department.objects.create(
        directorate=directorate,
        name_ar="قسم ٢",
        name_en="Dept Two",
        is_active=True,
    )
    directorate.is_active = False
    directorate.save()
    directorate.departments.update(is_active=False)
    dept1.refresh_from_db()
    dept2.refresh_from_db()
    assert not dept1.is_active and not dept2.is_active

    view = DirectorateDetailView()
    view.request = RequestFactory().patch("/")
    serializer = DirectorateSerializer(
        instance=directorate,
        data={"is_active": True},
        partial=True,
    )
    serializer.is_valid()
    view.perform_update(serializer)

    directorate.refresh_from_db()
    dept1.refresh_from_db()
    dept2.refresh_from_db()
    assert directorate.is_active
    assert dept1.is_active and dept2.is_active


# ---- Filter: Directorate (admin) ----


@pytest.mark.django_db
def test_directorate_filter_no_params(multiple_directorates):
    """Test DirectorateFilter with no params returns all directorates (admin list)."""
    factory = RequestFactory()
    request = factory.get("/")
    request.query_params = {}
    qs = Directorate.objects.all().order_by("name_en")
    filter_set = DirectorateFilter(request.GET, queryset=qs, request=request)
    assert filter_set.qs.count() == 3


@pytest.mark.django_db
def test_directorate_filter_is_active_true(multiple_directorates):
    """Test DirectorateFilter ?is_active=true returns only active directorates."""
    factory = RequestFactory()
    request = factory.get("/", {"is_active": "true"})
    request.query_params = request.GET
    qs = Directorate.objects.all().order_by("name_en")
    filter_set = DirectorateFilter(request.GET, queryset=qs, request=request)
    filtered = list(filter_set.qs)
    assert len(filtered) == 2
    assert all(d.is_active for d in filtered)


@pytest.mark.django_db
def test_directorate_filter_is_active_false(multiple_directorates):
    """Test DirectorateFilter ?is_active=false returns only inactive directorates."""
    factory = RequestFactory()
    request = factory.get("/", {"is_active": "false"})
    request.query_params = request.GET
    qs = Directorate.objects.all().order_by("name_en")
    filter_set = DirectorateFilter(request.GET, queryset=qs, request=request)
    filtered = list(filter_set.qs)
    assert len(filtered) == 1
    assert not filtered[0].is_active


@pytest.mark.django_db
def test_directorate_filter_search_name_en(multiple_directorates):
    """Test DirectorateFilter ?search=finance filters by name_en/name_ar (case-insensitive)."""
    factory = RequestFactory()
    request = factory.get("/", {"search": "finance"})
    request.query_params = request.GET
    qs = Directorate.objects.all().order_by("name_en")
    filter_set = DirectorateFilter(request.GET, queryset=qs, request=request)
    filtered = list(filter_set.qs)
    assert len(filtered) == 1
    assert "Finance" in filtered[0].name_en or "finance" in filtered[0].name_en.lower()


@pytest.mark.django_db
def test_directorate_filter_search_name_ar(multiple_directorates):
    """Test DirectorateFilter search by Arabic name."""
    factory = RequestFactory()
    request = factory.get("/", {"search": "إدارة أ"})
    request.query_params = request.GET
    qs = Directorate.objects.all().order_by("name_en")
    filter_set = DirectorateFilter(request.GET, queryset=qs, request=request)
    filtered = list(filter_set.qs)
    assert len(filtered) >= 1


@pytest.mark.django_db
def test_directorate_filter_search_empty_returns_all(multiple_directorates):
    """Test DirectorateFilter with empty search returns unfiltered queryset."""
    factory = RequestFactory()
    request = factory.get("/", {"search": ""})
    request.query_params = request.GET
    qs = Directorate.objects.all().order_by("name_en")
    filter_set = DirectorateFilter(request.GET, queryset=qs, request=request)
    assert filter_set.qs.count() == 3


# ---- Filter: Department (public) ----


@pytest.mark.django_db
def test_department_filter_no_params(multiple_departments, directorate):
    """Test DepartmentFilter (public) with no params returns all departments in queryset."""
    factory = RequestFactory()
    request = factory.get("/")
    request.query_params = {}
    qs = Department.objects.filter(directorate=directorate).order_by("name_en")
    filter_set = DepartmentFilter(request.GET, queryset=qs, request=request)
    assert filter_set.qs.count() == 3


@pytest.mark.django_db
def test_department_filter_by_directorate(multiple_departments, directorate):
    """Test DepartmentFilter ?directorate=<ulid> returns only departments for that directorate."""
    factory = RequestFactory()
    request = factory.get("/", {"directorate": str(directorate.id)})
    request.query_params = request.GET
    qs = Department.objects.all().order_by("name_en")
    filter_set = DepartmentFilter(request.GET, queryset=qs, request=request)
    filtered = list(filter_set.qs)
    assert len(filtered) == 3
    assert all(d.directorate_id == directorate.id for d in filtered)


@pytest.mark.django_db
def test_department_filter_by_directorate_empty_when_wrong_id(directorate):
    """Test DepartmentFilter with non-matching directorate id returns empty."""
    Department.objects.create(
        directorate=directorate,
        name_ar="قسم",
        name_en="Dept",
        is_active=True,
    )
    factory = RequestFactory()
    request = factory.get("/", {"directorate": "01HZXXXXXXXXXXXXXXXXXXXX"})
    request.query_params = request.GET
    qs = Department.objects.all()
    filter_set = DepartmentFilter(request.GET, queryset=qs, request=request)
    assert filter_set.qs.count() == 0


# ---- Filter: Department (admin) ----


@pytest.mark.django_db
def test_department_admin_filter_no_params(multiple_departments, directorate):
    """Test DepartmentAdminFilter with no params returns all departments."""
    factory = RequestFactory()
    request = factory.get("/")
    request.query_params = {}
    qs = Department.objects.all().order_by("name_en")
    filter_set = DepartmentAdminFilter(request.GET, queryset=qs, request=request)
    assert filter_set.qs.count() == 3


@pytest.mark.django_db
def test_department_admin_filter_by_directorate(multiple_departments, directorate):
    """Test DepartmentAdminFilter ?directorate=<ulid> filters by directorate."""
    factory = RequestFactory()
    request = factory.get("/", {"directorate": str(directorate.id)})
    request.query_params = request.GET
    qs = Department.objects.all().order_by("name_en")
    filter_set = DepartmentAdminFilter(request.GET, queryset=qs, request=request)
    assert filter_set.qs.count() == 3


@pytest.mark.django_db
def test_department_admin_filter_is_active_false(multiple_departments, directorate):
    """Test DepartmentAdminFilter ?is_active=false returns only inactive departments."""
    factory = RequestFactory()
    request = factory.get("/", {"is_active": "false"})
    request.query_params = request.GET
    qs = Department.objects.all().order_by("name_en")
    filter_set = DepartmentAdminFilter(request.GET, queryset=qs, request=request)
    filtered = list(filter_set.qs)
    assert len(filtered) == 1
    assert not filtered[0].is_active


@pytest.mark.django_db
def test_department_admin_filter_search(multiple_departments, directorate):
    """Test DepartmentAdminFilter ?search=finance filters by name_en/name_ar."""
    factory = RequestFactory()
    request = factory.get("/", {"search": "Finance"})
    request.query_params = request.GET
    qs = Department.objects.all().order_by("name_en")
    filter_set = DepartmentAdminFilter(request.GET, queryset=qs, request=request)
    filtered = list(filter_set.qs)
    assert len(filtered) == 1
    assert "Finance" in filtered[0].name_en
