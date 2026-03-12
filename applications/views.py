"""Views for the applications app."""

from typing import Any

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.generics import ListAPIView, ListCreateAPIView, RetrieveAPIView, RetrieveUpdateAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response

from applications.filters import DepartmentAdminFilter, DepartmentFilter, DirectorateFilter, ServiceApplicationFilter
from applications.models import Department, Directorate, ResearcherApplication
from applications.serializers import (
    DepartmentListSerializer,
    DepartmentSerializer,
    DirectorateListSerializer,
    DirectorateSerializer,
    ResearcherApplicationCreateSerializer,
    ResearcherApplicationDetailSerializer,
    ServiceApplicationListSerializer,
)
from identity.models import Role
from identity.permissions import HasAccessContext, HasPermissionWithContext
from workflow.services import submit_content_to_workflow

# Role.name max_length=500; reserve space for "Directorate Manager of " / "Department Manager of "
_MANAGER_ROLE_PREFIX_LEN = 24  # "Directorate Manager of "
_MANAGER_ROLE_NAME_MAX = 500

# Department manager role: "Department Manager of {dept_name} ({dir_name})" (max 500 chars)
_DEPT_MANAGER_PREFIX = "Department Manager of "  # 22 chars
_DEPT_MANAGER_DEPT_NAME_MAX = 240
_DEPT_MANAGER_DIR_NAME_MAX = 235  # 22 + 240 + " (" (2) + 235 + ")" (1) = 500


def _department_manager_role_name(
    department_name_en: str,
    directorate_name_en: str,
) -> str:
    """Build unique department manager role name including directorate (max 500 chars)."""
    dept = (department_name_en or "")[:_DEPT_MANAGER_DEPT_NAME_MAX]
    dir_ = (directorate_name_en or "")[:_DEPT_MANAGER_DIR_NAME_MAX]
    return f"{_DEPT_MANAGER_PREFIX}{dept} ({dir_})"


class ServiceApplicationListCreateView(ListCreateAPIView):
    """List and create service applications for the current citizen user.

    GET: List all applications for the current user with filter and pagination support.
    POST: Create a new researcher application and submit it to workflow.
    """

    serializer_class = ServiceApplicationListSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = ServiceApplicationFilter
    pagination_class = LimitOffsetPagination

    def get_permissions(self: "ServiceApplicationDetailView") -> list[BasePermission]:
        """Require authentication and CITIZEN access context only."""
        return [
            HasAccessContext(required_context="CITIZEN"),
        ]

    def get_queryset(self: "ServiceApplicationListCreateView") -> Any:
        """Return applications owned by the current user only."""
        return ResearcherApplication.objects.filter(
            user=self.request.user,
        ).order_by("-created_at")

    def get_serializer_class(self: "ServiceApplicationListCreateView") -> type:
        """Return appropriate serializer based on request method."""
        if self.request.method == "POST":
            return ResearcherApplicationCreateSerializer
        return ServiceApplicationListSerializer

    def get_serializer_context(self: "ServiceApplicationListCreateView") -> dict:
        """Add request to serializer context."""
        context = super().get_serializer_context()
        context["request"] = self.request
        return context

    def create(
        self: "ServiceApplicationListCreateView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Create a new researcher application and submit to workflow."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = serializer.save()

        # Submit to workflow
        submit_content_to_workflow(application, request.user)

        # Return the created application detail
        detail_serializer = ResearcherApplicationDetailSerializer(application)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)


class ServiceApplicationDetailView(RetrieveAPIView):
    """Retrieve a specific service application for the current citizen user."""

    serializer_class = ResearcherApplicationDetailSerializer

    def get_permissions(self: "ServiceApplicationDetailView") -> list[BasePermission]:
        """Require authentication and CITIZEN access context only."""
        return [
            HasAccessContext(required_context="CITIZEN"),
        ]

    def get_queryset(self: "ServiceApplicationDetailView") -> Any:
        """Return applications owned by the current user only."""
        return ResearcherApplication.objects.filter(user=self.request.user)


# ---- Public list views (no auth required) ----


class DirectorateListView(ListAPIView):
    """Public list view for directorates (id and names only). Only active directorates."""

    serializer_class = DirectorateListSerializer
    permission_classes = [AllowAny]
    queryset = Directorate.objects.filter(is_active=True).order_by("name_en")


class DepartmentListView(ListAPIView):
    """Public list view for departments (id and names only).

    Supports filter by directorate.
    Only active departments under active directorates are returned.
    """

    serializer_class = DepartmentListSerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend]
    filterset_class = DepartmentFilter
    queryset = (
        Department.objects.filter(is_active=True, directorate__is_active=True)
        .select_related("directorate")
        .order_by("name_en")
    )


# ---- Admin CRUD views ----


class DirectorateListCreateView(ListCreateAPIView):
    """List and create directorates (admin). Creates a manager role on create. Supports filter and search."""

    queryset = Directorate.objects.all().order_by("name_en")
    serializer_class = DirectorateSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = DirectorateFilter
    pagination_class = LimitOffsetPagination

    def perform_create(self: "DirectorateListCreateView", serializer: Any) -> None:
        """Create directorate then a role 'Directorate Manager of {name_en}' and link it."""
        directorate = serializer.save()
        max_en_len = _MANAGER_ROLE_NAME_MAX - _MANAGER_ROLE_PREFIX_LEN
        role_name = f"Directorate Manager of {directorate.name_en[:max_en_len]}"
        role, _ = Role.objects.get_or_create(
            name=role_name,
            is_protected=True,
            defaults={
                "description": f"Manager role for directorate: {directorate.name_en}",
            },
        )
        directorate.roles.add(role)

    def get_permissions(self: "DirectorateListCreateView") -> list[BasePermission]:
        """GET requires read_directorate, POST requires write_directorate."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "applications.directorate.read_directorate",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "applications.directorate.write_directorate",
                access_context="EMPLOYEE",
            ),
        ]


class DirectorateDetailView(RetrieveUpdateAPIView):
    """Retrieve or update a single directorate (admin). Delete not allowed; deactivate via PATCH is_active=False."""

    queryset = Directorate.objects.all()
    serializer_class = DirectorateSerializer

    def perform_update(self: "DirectorateDetailView", serializer: Any) -> None:
        """Perform update on directorate.

        Update directorate.
        If deactivated, deactivate all child departments.
        If reactivated, reactivate all child departments.
        If name_en changed, update directorate manager role and all departments' manager role names.
        """
        instance = serializer.instance
        old_name_en = instance.name_en
        old_is_active = instance.is_active
        super().perform_update(serializer)
        if old_is_active and not instance.is_active:
            instance.departments.update(is_active=False)
        elif not old_is_active and instance.is_active:
            instance.departments.update(is_active=True)
        new_name_en = instance.name_en
        if old_name_en != new_name_en:
            max_en_len = _MANAGER_ROLE_NAME_MAX - _MANAGER_ROLE_PREFIX_LEN
            new_dir_role_name = f"Directorate Manager of {new_name_en[:max_en_len]}"
            for role in instance.roles.filter(
                name__startswith="Directorate Manager of ",
            ):
                role.name = new_dir_role_name
                role.save()
                break
            for department in instance.departments.all():
                new_dept_role_name = _department_manager_role_name(
                    department.name_en,
                    new_name_en,
                )
                for role in department.roles.filter(
                    name__startswith=_DEPT_MANAGER_PREFIX,
                ):
                    role.name = new_dept_role_name
                    role.save()
                    break

    def get_permissions(self: "DirectorateDetailView") -> list[BasePermission]:
        """GET requires read_directorate, PUT/PATCH require write_directorate."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "applications.directorate.read_directorate",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "applications.directorate.write_directorate",
                access_context="EMPLOYEE",
            ),
        ]


class DepartmentListCreateView(ListCreateAPIView):
    """List and create departments (admin). Creates a manager role on create. Supports filter and search."""

    queryset = Department.objects.select_related("directorate").order_by("name_en")
    serializer_class = DepartmentSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = DepartmentAdminFilter
    pagination_class = LimitOffsetPagination

    def perform_create(self: "DepartmentListCreateView", serializer: Any) -> None:
        """Create department then a role 'Department Manager of {name_en} ({directorate.name_en})' and link it."""
        department = serializer.save()
        role_name = _department_manager_role_name(
            department.name_en,
            department.directorate.name_en,
        )
        role, _ = Role.objects.get_or_create(
            name=role_name,
            defaults={
                "description": f"Manager role for department: {department.name_en} ({department.directorate.name_en})",
                "is_protected": True,
            },
        )
        department.roles.add(role)

    def get_permissions(self: "DepartmentListCreateView") -> list[BasePermission]:
        """GET requires read_department, POST requires write_department."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "applications.department.read_department",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "applications.department.write_department",
                access_context="EMPLOYEE",
            ),
        ]


class DepartmentDetailView(RetrieveUpdateAPIView):
    """Retrieve or update a single department (admin). Delete not allowed; deactivate via PATCH is_active=False."""

    queryset = Department.objects.select_related("directorate")
    serializer_class = DepartmentSerializer

    def perform_update(self: "DepartmentDetailView", serializer: Any) -> None:
        """Update department; if name_en changed, update the linked manager role name (includes directorate)."""
        instance = serializer.instance
        old_name_en = instance.name_en
        super().perform_update(serializer)
        new_name_en = instance.name_en
        if old_name_en != new_name_en:
            new_role_name = _department_manager_role_name(
                new_name_en,
                instance.directorate.name_en,
            )
            for role in instance.roles.filter(name__startswith=_DEPT_MANAGER_PREFIX):
                role.name = new_role_name
                role.save()
                break

    def get_permissions(self: "DepartmentDetailView") -> list[BasePermission]:
        """GET requires read_department, PUT/PATCH require write_department."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "applications.department.read_department",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "applications.department.write_department",
                access_context="EMPLOYEE",
            ),
        ]
