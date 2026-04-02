"""Views for permission management API endpoints."""

from collections import defaultdict

from django.db.models import Count, QuerySet
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext_lazy as _
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import serializers, status
from rest_framework.generics import ListAPIView, ListCreateAPIView, RetrieveAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from identity.filters import PermissionFilter, RoleFilter, UserFilter
from identity.models import Permission, Role, RolePermission, User, UserRole
from identity.permissions import HasPermissionWithContext, invalidate_user_permissions_cache
from identity.serializers import (
    AssignPermissionsToRoleSerializer,
    AssignPermissionToRolesSerializer,
    AssignRolesToUserSerializer,
    BulkAssignRoleToUsersSerializer,
    PermissionSerializer,
    RoleCloneSerializer,
    RoleDetailSerializer,
    RoleListSerializer,
    UserPermissionDetailSerializer,
    UserWithRolesSerializer,
)

# ============================================================================
# Role Views
# ============================================================================


class RoleListCreateView(ListCreateAPIView):
    """List and create roles."""

    queryset = Role.objects.annotate(
        permission_count=Count("role_permissions"),
        user_count=Count("role_users"),
    ).order_by("-created_at")
    serializer_class = RoleListSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = RoleFilter
    pagination_class = LimitOffsetPagination
    ordering_fields = ["name", "name_ar", "created_at", "updated_at"]
    ordering = ["name"]

    def get_permissions(self: "RoleListCreateView") -> list[BasePermission]:
        """Return permission classes based on HTTP method."""
        if self.request.method == "POST":
            return [
                HasPermissionWithContext(
                    "identity.role.write_role",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "identity.role.read_role",
                access_context="EMPLOYEE",
            ),
        ]

    def perform_create(
        self: "RoleListCreateView",
        serializer: RoleListSerializer,
    ) -> None:
        """Create a role and write audit log."""
        instance = serializer.save()
        audit_log(
            actor=self.request.user,
            action="created",
            module=AuditModuleChoices.ROLES,
            request=self.request,
            content_object=instance,
            data_after=build_audit_snapshot(instance),
        )


class RoleRetrieveUpdateDestroyView(RetrieveUpdateDestroyAPIView):
    """Retrieve, update, and destroy a role."""

    queryset = Role.objects.annotate(
        permission_count=Count("role_permissions"),
        user_count=Count("role_users"),
    )

    def get_serializer_class(self: "RoleRetrieveUpdateDestroyView") -> type:
        """Return appropriate serializer class."""
        if self.request.method == "GET":
            return RoleDetailSerializer
        return RoleListSerializer

    def get_permissions(self: "RoleRetrieveUpdateDestroyView") -> list[BasePermission]:
        """Return permission classes based on HTTP method."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "identity.role.read_role",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "identity.role.write_role",
                access_context="EMPLOYEE",
            ),
        ]

    def update(
        self: "RoleRetrieveUpdateDestroyView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Update a role (prevent updating protected roles)."""
        role = self.get_object()
        if role.is_protected:
            raise serializers.ValidationError(
                {"error": _("Protected roles cannot be updated")},
                code="protected_role_cannot_be_updated",
            )
        _snapshot_before = build_audit_snapshot(role)
        response = super().update(request, *args, **kwargs)
        # Re-fetch the role to capture its latest fields.
        role.refresh_from_db()
        _db, _da = diff_snapshots(_snapshot_before, build_audit_snapshot(role))
        audit_log(
            actor=request.user,
            action="updated",
            module=AuditModuleChoices.ROLES,
            request=request,
            content_object=role,
            data_before=_db,
            data_after=_da,
        )
        return response

    def destroy(
        self: "RoleRetrieveUpdateDestroyView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Delete a role (prevent deletion of protected roles)."""
        role = self.get_object()
        if role.is_protected:
            raise serializers.ValidationError(
                {"error": _("Protected roles cannot be deleted")},
                code="protected_role_cannot_be_deleted",
            )
        _snapshot_before = build_audit_snapshot(role)
        response = super().destroy(request, *args, **kwargs)
        audit_log(
            actor=request.user,
            action="deleted",
            module=AuditModuleChoices.ROLES,
            request=request,
            content_object=role,
            data_before=_snapshot_before,
        )
        return response


class RoleCloneView(APIView):
    """Clone a role with optional new name and description."""

    def get_permissions(self: "RoleCloneView") -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "identity.role.write_role",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "RoleCloneView",
        request: Request,
        pk: str,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Clone a role."""
        original_role = get_object_or_404(Role, id=pk)
        _snapshot_before = build_audit_snapshot(original_role)

        serializer = RoleCloneSerializer(
            data=request.data,
            context={"original_role": original_role},
        )
        serializer.is_valid(raise_exception=True)
        new_role = serializer.save()
        audit_log(
            actor=request.user,
            action="cloned",
            module=AuditModuleChoices.ROLES,
            request=request,
            content_object=new_role,
            data_before=_snapshot_before,
            data_after=build_audit_snapshot(new_role),
            additional_data={"source_role_id": str(original_role.id)},
        )

        response_serializer = RoleDetailSerializer(new_role)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)


# ============================================================================
# Permission Views
# ============================================================================


class PermissionListView(ListAPIView):
    """List permissions."""

    queryset = Permission.objects.all().order_by("-created_at")
    serializer_class = PermissionSerializer
    filter_backends = [DjangoFilterBackend]
    pagination_class = LimitOffsetPagination
    filterset_class = PermissionFilter
    ordering_fields = ["code", "created_at"]
    ordering = ["code"]

    def get_permissions(self: "PermissionListView") -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "identity.permission.read_permission",
                access_context="EMPLOYEE",
            ),
        ]

    def get_queryset(self: "PermissionListView") -> QuerySet:
        """Get queryset with annotations."""
        queryset = super().get_queryset()
        return queryset.annotate(role_count=Count("permission_roles"))


class PermissionRetrieveView(RetrieveAPIView):
    """Retrieve a permission."""

    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer

    def get_permissions(self: "PermissionRetrieveView") -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "identity.permission.read_permission",
                access_context="EMPLOYEE",
            ),
        ]


class PermissionTreeView(APIView):
    """Get permissions organized in a tree structure (app -> model -> action)."""

    def get_permissions(self: "PermissionTreeView") -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "identity.permission.read_permission",
                access_context="EMPLOYEE",
            ),
        ]

    def get(
        self: "PermissionTreeView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Get permission tree."""
        queryset = Permission.objects.all().order_by("-created_at")

        # Apply filters if provided
        app = request.query_params.get("app")
        if app:
            queryset = queryset.filter(code__startswith=f"{app}.")

        model = request.query_params.get("model")
        if model and app:
            queryset = queryset.filter(code__startswith=f"{app}.{model}.")

        action_filter = request.query_params.get("action")
        if action_filter:
            queryset = queryset.filter(code__contains=f".{action_filter}_")

        tree = defaultdict(lambda: defaultdict(dict))

        for perm in queryset:
            app_name = perm.code.split(".")[0] if "." in perm.code else ""
            parts = perm.code.split(".")
            if len(parts) >= 2:
                model_name = parts[1]

                if app_name and model_name:
                    serializer = PermissionSerializer(perm)
                    tree[app_name][model_name][perm.code] = serializer.data

        return Response(dict(tree), status=status.HTTP_200_OK)


# ============================================================================
# User-Role Assignment Views
# ============================================================================


class UserRolesAssignmentView(APIView):
    """View for assigning multiple roles to one user."""

    def get_permissions(self: "UserRolesAssignmentView") -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "identity.user_role.write_user_role",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "UserRolesAssignmentView",
        request: Request,
        user_id: str,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Replace all role assignments for a user.

        If role_ids is empty, removes all roles from the user.
        Otherwise, removes all existing role assignments and assigns only the specified roles.

        This endpoint is intended for managing EMPLOYEE users only.
        """
        user = get_object_or_404(User, id=user_id)

        # Ensure user is an employee (has at least one identity account with employee context)
        has_employee_identity = user.identity_accounts.filter(
            allows_employee_context=True,
            is_active=True,
        ).exists()
        if not has_employee_identity:
            raise serializers.ValidationError(
                {
                    "error": _(
                        "Roles can only be assigned to employee users with employee context.",
                    ),
                },
                code="user_not_employee",
            )

        serializer = AssignRolesToUserSerializer(
            data=request.data,
            context={"user": user},
        )
        # Capture roles before update so audit log shows exact diff.
        roles_before_rows = list(
            user.user_roles.select_related("role").values(
                "role_id",
                "role__name",
                "role__name_ar",
            ),
        )
        roles_before_by_id = {
            str(row["role_id"]): {
                "role_id": str(row["role_id"]),
                "role_name": row.get("role__name"),
                "role_name_ar": row.get("role__name_ar"),
            }
            for row in roles_before_rows
        }
        roles_before_ids = set(roles_before_by_id.keys())

        serializer.is_valid(raise_exception=True)
        result = serializer.save()

        # Capture roles after update so audit log shows exact diff.
        roles_after_rows = list(
            user.user_roles.select_related("role").values(
                "role_id",
                "role__name",
                "role__name_ar",
            ),
        )
        roles_after_by_id = {
            str(row["role_id"]): {
                "role_id": str(row["role_id"]),
                "role_name": row.get("role__name"),
                "role_name_ar": row.get("role__name_ar"),
            }
            for row in roles_after_rows
        }
        roles_after_ids = set(roles_after_by_id.keys())

        roles_added_ids = roles_after_ids - roles_before_ids
        roles_removed_ids = roles_before_ids - roles_after_ids
        roles_added = [roles_after_by_id[rid] for rid in roles_added_ids]
        roles_removed = [roles_before_by_id[rid] for rid in roles_removed_ids]

        # Invalidate user permissions cache
        invalidate_user_permissions_cache(user)

        audit_log(
            actor=request.user,
            action="roles_assigned_to_user",
            module=AuditModuleChoices.USERS,
            request=request,
            additional_data={
                "target_user_id": str(user_id),
                "roles_before": list(roles_before_by_id.values()),
                "roles_after": list(roles_after_by_id.values()),
                "roles_added": roles_added,
                "roles_removed": roles_removed,
            },
        )

        return Response(
            result,
            status=status.HTTP_200_OK,
        )


class BulkUserRoleAssignmentView(APIView):
    """View for assigning one role to multiple users."""

    def get_permissions(self: "BulkUserRoleAssignmentView") -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "identity.user_role.write_user_role",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "BulkUserRoleAssignmentView",
        request: Request,
        role_id: str,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Assign one role to multiple users."""
        role = get_object_or_404(Role, id=role_id)
        serializer = BulkAssignRoleToUsersSerializer(
            data=request.data,
            context={"role": role},
        )
        serializer.is_valid(raise_exception=True)

        user_ids = serializer.validated_data["user_ids"]
        employee_user_ids = set(
            User.objects.filter(
                id__in=user_ids,
                identity_accounts__allows_employee_context=True,
                identity_accounts__is_active=True,
            )
            .distinct()
            .values_list("id", flat=True),
        )
        users_before_ids = set(
            UserRole.objects.filter(
                role=role,
                user_id__in=employee_user_ids,
            ).values_list(
                "user_id",
                flat=True,
            ),
        )

        result = serializer.save()

        users_after_ids = set(
            UserRole.objects.filter(
                role=role,
                user_id__in=employee_user_ids,
            ).values_list(
                "user_id",
                flat=True,
            ),
        )
        users_added_ids = users_after_ids - users_before_ids
        users_removed_ids = users_before_ids - users_after_ids

        audit_log(
            actor=request.user,
            action="role_assigned_to_users",
            module=AuditModuleChoices.USERS,
            request=request,
            additional_data={
                "role_id": request.data.get("role_id") or role_id,
                "users_before": sorted(users_before_ids),
                "users_after": sorted(users_after_ids),
                "users_added": sorted(users_added_ids),
                "users_removed": sorted(users_removed_ids),
            },
        )

        return Response(
            result,
            status=status.HTTP_200_OK,
        )


# ============================================================================
# Role-Permission Assignment Views
# ============================================================================


class RolePermissionsAssignmentView(APIView):
    """View for assigning multiple permissions to one role."""

    def get_permissions(self: "RolePermissionsAssignmentView") -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "identity.role_permission.write_role_permission",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "RolePermissionsAssignmentView",
        request: Request,
        role_id: str,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Replace all permission assignments for a role.

        If permission_ids is empty, removes all permissions from the role.
        Otherwise, removes all existing permission assignments and assigns only the specified permissions.
        """
        role = get_object_or_404(Role, id=role_id)

        if role.is_protected:
            raise serializers.ValidationError(
                {"error": _("Cannot assign permissions to protected roles")},
                code="protected_role_cannot_assign_permissions",
            )

        serializer = AssignPermissionsToRoleSerializer(
            data=request.data,
            context={"role": role},
        )

        permissions_before_ids = set(
            RolePermission.objects.filter(role=role).values_list(
                "permission_id",
                flat=True,
            ),
        )
        serializer.is_valid(raise_exception=True)
        result = serializer.save()

        permissions_after_ids = set(
            RolePermission.objects.filter(role=role).values_list(
                "permission_id",
                flat=True,
            ),
        )
        permissions_added_ids = permissions_after_ids - permissions_before_ids
        permissions_removed_ids = permissions_before_ids - permissions_after_ids

        audit_log(
            actor=request.user,
            action="permissions_assigned_to_role",
            module=AuditModuleChoices.ROLES,
            request=request,
            additional_data={
                "role_id": str(role_id),
                "permissions_before": sorted(permissions_before_ids),
                "permissions_after": sorted(permissions_after_ids),
                "permissions_added": sorted(permissions_added_ids),
                "permissions_removed": sorted(permissions_removed_ids),
            },
        )

        return Response(
            result,
            status=status.HTTP_200_OK,
        )


class PermissionRolesAssignmentView(APIView):
    """View for assigning one permission to multiple roles."""

    def get_permissions(self: "PermissionRolesAssignmentView") -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "identity.role_permission.write_role_permission",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "PermissionRolesAssignmentView",
        request: Request,
        permission_id: str,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Assign one permission to multiple roles."""
        permission = get_object_or_404(Permission, id=permission_id)
        serializer = AssignPermissionToRolesSerializer(
            data=request.data,
            context={"permission": permission},
        )

        roles_before_ids = set(
            RolePermission.objects.filter(permission=permission).values_list(
                "role_id",
                flat=True,
            ),
        )
        serializer.is_valid(raise_exception=True)
        result = serializer.save()

        roles_after_ids = set(
            RolePermission.objects.filter(permission=permission).values_list(
                "role_id",
                flat=True,
            ),
        )
        roles_added_ids = roles_after_ids - roles_before_ids
        roles_removed_ids = roles_before_ids - roles_after_ids

        audit_log(
            actor=request.user,
            action="permission_assigned_to_roles",
            module=AuditModuleChoices.ROLES,
            request=request,
            additional_data={
                "permission_id": request.data.get("permission_id") or permission_id,
                "roles_before": sorted(roles_before_ids),
                "roles_after": sorted(roles_after_ids),
                "roles_added": sorted(roles_added_ids),
                "roles_removed": sorted(roles_removed_ids),
            },
        )

        return Response(
            result,
            status=status.HTTP_200_OK,
        )


# ============================================================================
# User Management Views
# ============================================================================


class UserListView(ListAPIView):
    """List EMPLOYEE users with role information."""

    # Only list users that have at least one identity account with employee context
    queryset = (
        User.objects.filter(
            identity_accounts__allows_employee_context=True,
            identity_accounts__is_active=True,
        )
        .distinct()
        .order_by("-created_at")
    )
    pagination_class = LimitOffsetPagination
    serializer_class = UserWithRolesSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = UserFilter
    ordering_fields = ["full_name", "email", "created_at"]
    ordering = ["created_at"]

    def get_permissions(self: "UserListView") -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "identity.user.read_user",
                access_context="EMPLOYEE",
            ),
        ]


class UserRetrieveView(RetrieveAPIView):
    """Retrieve an EMPLOYEE user with detailed permission information."""

    # Only allow fetching users that have employee context
    queryset = User.objects.filter(
        identity_accounts__allows_employee_context=True,
        identity_accounts__is_active=True,
    ).distinct()
    serializer_class = UserPermissionDetailSerializer

    def get_permissions(self: "UserRetrieveView") -> list[BasePermission]:
        """Return permission classes."""
        return [
            HasPermissionWithContext(
                "identity.user.read_user",
                access_context="EMPLOYEE",
            ),
        ]
