"""Views for the applications app."""

import logging
from typing import Any

from django.utils.translation import gettext_lazy as _
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.generics import ListAPIView, ListCreateAPIView, RetrieveAPIView, RetrieveUpdateAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response

from applications.filters import (
    DepartmentAdminFilter,
    DepartmentFilter,
    DirectorateFilter,
    ExternalEntityExcelApplicationFilter,
    RequestDataApplicationFilter,
    ServiceApplicationFilter,
)
from applications.models import (
    Department,
    Directorate,
    ExternalEntityExcelApplication,
    RequestDataApplication,
    ResearcherApplication,
)
from applications.serializers import (
    DepartmentListSerializer,
    DepartmentSerializer,
    DirectorateListSerializer,
    DirectorateSerializer,
    ExternalEntityExcelApplicationCreateSerializer,
    ExternalEntityExcelApplicationEmployeeDetailSerializer,
    LiaisonOfficerRoleSerializer,
    RequestDataApplicationCreateSerializer,
    RequestDataApplicationDetailSerializer,
    RequestDataApplicationListSerializer,
    ResearcherApplicationCreateSerializer,
    ResearcherApplicationDetailSerializer,
    ServiceApplicationListSerializer,
)
from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from identity.models import Role
from identity.permissions import HasAccessContext, HasPermissionWithContext
from workflow.services import submit_content_to_workflow

logger = logging.getLogger(__name__)

# Role.name max_length=500; reserve space for "Directorate Manager of " / "Department Manager of "
_MANAGER_ROLE_PREFIX_LEN = 24  # "Directorate Manager of "
_MANAGER_ROLE_NAME_MAX = 500
_MANAGER_ROLE_PREFIX_AR = "مدير مديرية "
_MANAGER_ROLE_PREFIX_AR_LEN = 11

_DATA_AUDITOR_PREFIX_EN = "Data Auditor of "
_DATA_AUDITOR_PREFIX_LEN = len(_DATA_AUDITOR_PREFIX_EN)
_DATA_AUDITOR_PREFIX_AR = "مدقق بيانات - "
_DATA_AUDITOR_PREFIX_AR_LEN = len(_DATA_AUDITOR_PREFIX_AR)

# Department manager role: "Department Manager of {dept_name} ({dir_name})" (max 500 chars)
_DEPT_MANAGER_PREFIX = "Department Manager of "  # 22 chars
_DEPT_MANAGER_DEPT_NAME_MAX = 240
_DEPT_MANAGER_DIR_NAME_MAX = 235  # 22 + 240 + " (" (2) + 235 + ")" (1) = 500
_DEPT_MANAGER_PREFIX_AR = "مدير قسم "
_DEPT_MANAGER_DEPT_NAME_AR_MAX = 220
_DEPT_MANAGER_DIR_NAME_AR_MAX = 268  # 8 + 220 + " (" (2) + 268 + ")" (1) = 499


def _department_manager_role_name(
    department_name_en: str,
    directorate_name_en: str,
) -> str:
    """Build unique department manager role name including directorate (max 500 chars)."""
    dept = (department_name_en or "")[:_DEPT_MANAGER_DEPT_NAME_MAX]
    dir_ = (directorate_name_en or "")[:_DEPT_MANAGER_DIR_NAME_MAX]
    return f"{_DEPT_MANAGER_PREFIX}{dept} ({dir_})"


def _directorate_manager_role_name_ar(directorate_name_ar: str) -> str:
    """Build Arabic directorate manager role name (max 500 chars)."""
    max_ar_len = _MANAGER_ROLE_NAME_MAX - _MANAGER_ROLE_PREFIX_AR_LEN
    return f"{_MANAGER_ROLE_PREFIX_AR}{(directorate_name_ar or '')[:max_ar_len]}"


def _data_auditor_role_name_en(directorate_name_en: str) -> str:
    """Build English data-auditor role name for a directorate (max 500 chars)."""
    max_en_len = _MANAGER_ROLE_NAME_MAX - _DATA_AUDITOR_PREFIX_LEN
    return f"{_DATA_AUDITOR_PREFIX_EN}{(directorate_name_en or '')[:max_en_len]}"


def _data_auditor_role_name_ar(directorate_name_ar: str) -> str:
    """Build Arabic data-auditor role name (max 500 chars)."""
    max_ar_len = _MANAGER_ROLE_NAME_MAX - _DATA_AUDITOR_PREFIX_AR_LEN
    return f"{_DATA_AUDITOR_PREFIX_AR}{(directorate_name_ar or '')[:max_ar_len]}"


def _department_manager_role_name_ar(
    department_name_ar: str,
    directorate_name_ar: str,
) -> str:
    """Build Arabic department manager role name including directorate (max 500 chars)."""
    dept = (department_name_ar or "")[:_DEPT_MANAGER_DEPT_NAME_AR_MAX]
    dir_ = (directorate_name_ar or "")[:_DEPT_MANAGER_DIR_NAME_AR_MAX]
    return f"{_DEPT_MANAGER_PREFIX_AR}{dept} ({dir_})"


def _get_application_type_param(request: Request) -> str | None:
    """Return application_type from query params or request body (normalized)."""
    value = request.query_params.get("application_type") or (
        request.data.get("application_type") if hasattr(request, "data") else None
    )
    if not value:
        return None
    return value.strip().lower() if isinstance(value, str) else None


class ServiceApplicationListCreateView(ListCreateAPIView):
    """List and create service applications for the current citizen user.

    GET: List applications. Use ?application_type=researcher|request_data to filter;
         without it, returns both types combined (sorted by created_at).
    POST: Create an application. Require application_type in body: "researcher" or "request_data".
    """

    filter_backends = [DjangoFilterBackend]
    pagination_class = LimitOffsetPagination
    filterset_class = ServiceApplicationFilter

    def get_permissions(
        self: "ServiceApplicationListCreateView",
    ) -> list[BasePermission]:
        """Require authentication and CITIZEN access context only."""
        return [
            HasAccessContext(required_context="CITIZEN"),
        ]

    def get_queryset(self: "ServiceApplicationListCreateView") -> Any:
        """Return queryset for the requested application_type.

        Only used when ?application_type=researcher or ?application_type=request_data.
        When no application_type is given, list() returns both types combined and does not use this.
        """
        app_type = _get_application_type_param(self.request)
        user = self.request.user
        if app_type == "request_data":
            self.filterset_class = RequestDataApplicationFilter
            return (
                RequestDataApplication.objects.filter(user=user)
                .select_related("directorate")
                .order_by("-created_at")
            )
        self.filterset_class = ServiceApplicationFilter
        return ResearcherApplication.objects.filter(user=user).order_by("-created_at")

    def get_serializer_context(self: "ServiceApplicationListCreateView") -> dict:
        """Add request to serializer context."""
        context = super().get_serializer_context()
        context["request"] = self.request
        return context

    def list(
        self: "ServiceApplicationListCreateView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """List applications; when no application_type filter, return both types combined."""
        app_type = _get_application_type_param(request)
        if app_type:
            return super().list(request, *args, **kwargs)
        researcher_qs = ResearcherApplication.objects.filter(
            user=request.user,
        ).order_by("-created_at")
        request_data_qs = (
            RequestDataApplication.objects.filter(user=request.user)
            .select_related("directorate")
            .order_by("-created_at")
        )
        researcher_data = ServiceApplicationListSerializer(
            researcher_qs,
            many=True,
        ).data
        request_data_data = RequestDataApplicationListSerializer(
            request_data_qs,
            many=True,
        ).data
        combined = list(researcher_data) + list(request_data_data)
        combined.sort(key=lambda x: x.get("created_at") or "", reverse=True)
        logger.info(
            "Combined service applications listed",
            extra={
                "event": "applications.service_application.list.combined",
                "researcher_count": len(researcher_data),
                "request_data_count": len(request_data_data),
                "total_count": len(combined),
            },
        )
        return Response(combined)

    def create(
        self: "ServiceApplicationListCreateView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Create researcher or request_data application based on application_type in body."""
        app_type = _get_application_type_param(request)
        logger.info(
            "Service application create started",
            extra={
                "event": "applications.service_application.create.started",
                "application_type": app_type or "researcher",
                "actor_user_id": str(getattr(request.user, "id", "")),
            },
        )
        if app_type == "request_data":
            serializer = RequestDataApplicationCreateSerializer(
                data=request.data,
                context=self.get_serializer_context(),
            )
            serializer.is_valid(raise_exception=True)
            application = serializer.save()
            logger.info(
                "Service application saved",
                extra={
                    "event": "applications.service_application.create.saved",
                    "application_id": str(application.id),
                    "application_type": "request_data",
                },
            )
            submit_content_to_workflow(application, request.user, request=request)
            logger.info(
                "Service application workflow submitted",
                extra={
                    "event": "applications.service_application.workflow.submitted",
                    "application_id": str(application.id),
                    "application_type": "request_data",
                },
            )
            audit_log(
                actor=request.user,
                action="submitted",
                module=AuditModuleChoices.REQUEST_DATA_APPLICATIONS,
                request=request,
                content_object=application,
                data_after=build_audit_snapshot(application),
            )
            detail_serializer = RequestDataApplicationDetailSerializer(application)
        else:
            if app_type and app_type != "researcher":
                raise DRFValidationError(
                    {"application_type": _("Must be 'researcher' or 'request_data'.")},
                )
            serializer = ResearcherApplicationCreateSerializer(
                data=request.data,
                context=self.get_serializer_context(),
            )
            serializer.is_valid(raise_exception=True)
            application = serializer.save()
            logger.info(
                "Service application saved",
                extra={
                    "event": "applications.service_application.create.saved",
                    "application_id": str(application.id),
                    "application_type": "researcher",
                },
            )
            submit_content_to_workflow(application, request.user, request=request)
            logger.info(
                "Service application workflow submitted",
                extra={
                    "event": "applications.service_application.workflow.submitted",
                    "application_id": str(application.id),
                    "application_type": "researcher",
                },
            )
            audit_log(
                actor=request.user,
                action="submitted",
                module=AuditModuleChoices.RESEARCHER_APPLICATION,
                request=request,
                content_object=application,
                data_after=build_audit_snapshot(application),
            )
            detail_serializer = ResearcherApplicationDetailSerializer(application)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)


class ServiceApplicationDetailView(RetrieveAPIView):
    """Retrieve a specific service application (researcher or request_data) by pk."""

    def get_permissions(self: "ServiceApplicationDetailView") -> list[BasePermission]:
        """Require authentication and CITIZEN access context only."""
        return [
            HasAccessContext(required_context="CITIZEN"),
        ]

    def get_queryset(self: "ServiceApplicationDetailView") -> Any:
        """Not used; get_object resolves from both models."""
        return ResearcherApplication.objects.none()

    def get_object(
        self: "ServiceApplicationDetailView",
    ) -> ResearcherApplication | RequestDataApplication:
        """Resolve pk against researcher and request_data applications owned by the user."""
        pk = self.kwargs["pk"]
        user = self.request.user
        obj = ResearcherApplication.objects.filter(user=user, pk=pk).first()
        if obj is not None:
            return obj
        obj = (
            RequestDataApplication.objects.filter(user=user, pk=pk)
            .select_related("directorate", "department")
            .first()
        )
        if obj is not None:
            return obj
        from rest_framework.exceptions import NotFound

        logger.warning(
            "Service application detail access denied or not found",
            extra={
                "event": "applications.service_application.detail.denied",
                "application_id": str(pk),
                "actor_user_id": str(getattr(user, "id", "")),
            },
        )
        raise NotFound()

    def retrieve(
        self: "ServiceApplicationDetailView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Return detail using the serializer that matches the resolved application type."""
        obj = self.get_object()
        if isinstance(obj, RequestDataApplication):
            serializer = RequestDataApplicationDetailSerializer(obj)
        else:
            serializer = ResearcherApplicationDetailSerializer(obj)
        return Response(serializer.data)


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
        logger.info(
            "Directorate created",
            extra={
                "event": "applications.directorate.created",
                "directorate_id": str(directorate.id),
            },
        )
        max_en_len = _MANAGER_ROLE_NAME_MAX - _MANAGER_ROLE_PREFIX_LEN
        role_name = f"Directorate Manager of {directorate.name_en[:max_en_len]}"
        role_name_ar = _directorate_manager_role_name_ar(directorate.name_ar)
        role, _ = Role.objects.get_or_create(
            name=role_name,
            is_protected=True,
            defaults={
                "name_ar": role_name_ar,
                "description": f"Manager role for directorate: {directorate.name_en}",
            },
        )
        directorate.roles.add(role)
        auditor_name = _data_auditor_role_name_en(directorate.name_en)
        auditor_name_ar = _data_auditor_role_name_ar(directorate.name_ar)
        auditor_role, _ = Role.objects.get_or_create(
            name=auditor_name,
            is_protected=True,
            defaults={
                "name_ar": auditor_name_ar,
                "description": f"Data auditor role for directorate: {directorate.name_en}",
            },
        )
        directorate.roles.add(auditor_role)
        audit_log(
            actor=getattr(self.request, "user", None),
            action="created",
            module=AuditModuleChoices.ORGANIZATION,
            request=self.request,
            content_object=directorate,
            data_after=build_audit_snapshot(directorate),
        )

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

    def perform_update(  # noqa: C901
        self: "DirectorateDetailView",
        serializer: Any,
    ) -> None:  # noqa: C901
        """Perform update on directorate.

        Update directorate.
        If deactivated, deactivate all child departments.
        If reactivated, reactivate all child departments.
        If name_en changed, update directorate manager role and all departments' manager role names.
        """
        instance = serializer.instance
        old_name_en = instance.name_en
        old_name_ar = instance.name_ar
        old_is_active = instance.is_active
        _snapshot_before = build_audit_snapshot(instance)
        super().perform_update(serializer)
        departments_updated_count = 0
        roles_renamed_count = 0
        if old_is_active and not instance.is_active:
            departments_updated_count = instance.departments.update(is_active=False)
        elif not old_is_active and instance.is_active:
            departments_updated_count = instance.departments.update(is_active=True)
        new_name_en = instance.name_en
        if old_name_en != new_name_en:
            max_en_len = _MANAGER_ROLE_NAME_MAX - _MANAGER_ROLE_PREFIX_LEN
            new_dir_role_name = f"Directorate Manager of {new_name_en[:max_en_len]}"
            for role in instance.roles.filter(
                name__startswith="Directorate Manager of ",
            ):
                role.name = new_dir_role_name
                role.save()
                roles_renamed_count += 1
                break
            new_auditor_name = _data_auditor_role_name_en(new_name_en)
            for role in instance.roles.filter(
                name__startswith=_DATA_AUDITOR_PREFIX_EN,
            ):
                role.name = new_auditor_name
                role.save()
                roles_renamed_count += 1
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
                    roles_renamed_count += 1
                    break
        if old_name_ar != instance.name_ar:
            new_mgr_ar = _directorate_manager_role_name_ar(instance.name_ar)
            for role in instance.roles.filter(
                name__startswith="Directorate Manager of ",
            ):
                role.name_ar = new_mgr_ar
                role.save(update_fields=["name_ar", "updated_at"])
                roles_renamed_count += 1
                break
            new_auditor_ar = _data_auditor_role_name_ar(instance.name_ar)
            for role in instance.roles.filter(
                name__startswith=_DATA_AUDITOR_PREFIX_EN,
            ):
                role.name_ar = new_auditor_ar
                role.save(update_fields=["name_ar", "updated_at"])
                roles_renamed_count += 1
                break
        logger.info(
            "Directorate updated",
            extra={
                "event": "applications.directorate.updated",
                "directorate_id": str(instance.id),
                "name_en_changed": old_name_en != instance.name_en,
                "name_ar_changed": old_name_ar != instance.name_ar,
                "active_changed": old_is_active != instance.is_active,
                "departments_updated_count": departments_updated_count,
                "roles_renamed_count": roles_renamed_count,
            },
        )
        _db, _da = diff_snapshots(_snapshot_before, build_audit_snapshot(instance))
        audit_log(
            actor=getattr(self.request, "user", None),
            action="updated",
            module=AuditModuleChoices.ORGANIZATION,
            request=self.request,
            content_object=instance,
            data_before=_db,
            data_after=_da,
        )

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
        role_name_ar = _department_manager_role_name_ar(
            department.name_ar,
            department.directorate.name_ar,
        )
        role, _ = Role.objects.get_or_create(
            name=role_name,
            defaults={
                "name_ar": role_name_ar,
                "description": f"Manager role for department: {department.name_en} ({department.directorate.name_en})",
                "is_protected": True,
            },
        )
        department.roles.add(role)
        logger.info(
            "Department created",
            extra={
                "event": "applications.department.created",
                "department_id": str(department.id),
                "directorate_id": str(department.directorate_id),
                "manager_role_created": bool(role),
            },
        )
        audit_log(
            actor=getattr(self.request, "user", None),
            action="created",
            module=AuditModuleChoices.ORGANIZATION,
            request=self.request,
            content_object=department,
            data_after=build_audit_snapshot(department),
        )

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
        _snapshot_before = build_audit_snapshot(instance)
        super().perform_update(serializer)
        new_name_en = instance.name_en
        role_renamed = False
        if old_name_en != new_name_en:
            new_role_name = _department_manager_role_name(
                new_name_en,
                instance.directorate.name_en,
            )
            for role in instance.roles.filter(name__startswith=_DEPT_MANAGER_PREFIX):
                role.name = new_role_name
                role.save()
                role_renamed = True
                break
        logger.info(
            "Department updated",
            extra={
                "event": "applications.department.updated",
                "department_id": str(instance.id),
                "name_changed": old_name_en != new_name_en,
                "role_renamed": role_renamed,
            },
        )
        _db, _da = diff_snapshots(_snapshot_before, build_audit_snapshot(instance))
        audit_log(
            actor=getattr(self.request, "user", None),
            action="updated",
            module=AuditModuleChoices.ORGANIZATION,
            request=self.request,
            content_object=instance,
            data_before=_db,
            data_after=_da,
        )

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


class LiaisonOfficerRoleListView(ListAPIView):
    """List liaison-officer roles (ضابط ارتباط) for external-entity Excel workflow."""

    serializer_class = LiaisonOfficerRoleSerializer
    pagination_class = None

    def get_queryset(self: "LiaisonOfficerRoleListView") -> Any:
        """Active roles flagged as liaison officers."""
        return Role.objects.filter(
            is_liaison_officer=True,
            is_active=True,
        ).order_by("name_ar")

    def get_permissions(self: "LiaisonOfficerRoleListView") -> list[BasePermission]:
        """Same permission as submitting the workflow (picker data for the form)."""
        return [
            HasPermissionWithContext(
                "applications.external_entity_excel.read_externalentityexcelapplication",
                access_context="EMPLOYEE",
            ),
        ]


class ExternalEntityExcelApplicationListCreateView(ListCreateAPIView):
    """List and create external-entity Excel workflow applications (employee)."""

    serializer_class = ExternalEntityExcelApplicationCreateSerializer
    parser_classes = [MultiPartParser, FormParser]
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = ExternalEntityExcelApplicationFilter

    def get_permissions(
        self: "ExternalEntityExcelApplicationListCreateView",
    ) -> list[BasePermission]:
        """GET requires read permission, POST requires write permission."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "applications.external_entity_excel.read_externalentityexcelapplication",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "applications.external_entity_excel.write_externalentityexcelapplication",
                access_context="EMPLOYEE",
            ),
        ]

    def get_queryset(self: "ExternalEntityExcelApplicationListCreateView") -> Any:
        """Return all external-entity Excel applications (employee view)."""
        return ExternalEntityExcelApplication.objects.select_related(
            "user",
            "directorate",
            "liaison_officer_role",
        ).order_by("-created_at")

    def get_serializer_class(
        self: "ExternalEntityExcelApplicationListCreateView",
    ) -> Any:
        """Use detail serializer for GET, create serializer for POST."""
        if self.request.method == "GET":
            return ExternalEntityExcelApplicationEmployeeDetailSerializer
        return ExternalEntityExcelApplicationCreateSerializer

    def perform_create(
        self: "ExternalEntityExcelApplicationListCreateView",
        serializer: Any,
    ) -> None:
        """Create application, attach templates, start workflow, and audit."""
        application = serializer.save()
        logger.info(
            "External excel application created",
            extra={
                "event": "applications.external_excel.created",
                "application_id": str(application.id),
                "directorate_id": str(application.directorate_id),
            },
        )
        try:
            submit_content_to_workflow(
                application,
                self.request.user,
                request=self.request,
            )
            logger.info(
                "External excel application workflow submitted",
                extra={
                    "event": "applications.external_excel.workflow.submitted",
                    "application_id": str(application.id),
                },
            )
        except Exception:
            logger.error(
                "Failed to submit external excel application to workflow",
                extra={
                    "event": "applications.external_excel.workflow.submit_failed",
                    "application_id": str(application.id),
                },
                exc_info=True,
            )
            raise
        audit_log(
            actor=self.request.user,
            action="submitted",
            module=AuditModuleChoices.EXTERNAL_ENTITY_EXCEL_APPLICATION,
            request=self.request,
            content_object=application,
            data_after=build_audit_snapshot(application),
        )


class ExternalEntityExcelApplicationDetailView(RetrieveAPIView):
    """Retrieve a single external-entity Excel workflow application (employee)."""

    serializer_class = ExternalEntityExcelApplicationEmployeeDetailSerializer

    def get_permissions(
        self: "ExternalEntityExcelApplicationDetailView",
    ) -> list[BasePermission]:
        """Require read permission for external-entity Excel applications."""
        return [
            HasPermissionWithContext(
                "applications.external_entity_excel.read_externalentityexcelapplication",
                access_context="EMPLOYEE",
            ),
        ]

    def get_queryset(self: "ExternalEntityExcelApplicationDetailView") -> Any:
        """Return all external-entity Excel applications (employee view)."""
        return ExternalEntityExcelApplication.objects.select_related(
            "user",
            "directorate",
            "liaison_officer_role",
        )
