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

from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from identity.filters import PermissionFilter, RoleFilter, UserFilter
from identity.models import Permission, Role, User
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
        return super().update(request, *args, **kwargs)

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
        return super().destroy(request, *args, **kwargs)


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

        serializer = RoleCloneSerializer(
            data=request.data,
            context={"original_role": original_role},
        )
        serializer.is_valid(raise_exception=True)
        new_role = serializer.save()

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
        serializer.is_valid(raise_exception=True)
        result = serializer.save()

        # Invalidate user permissions cache
        invalidate_user_permissions_cache(user)

        audit_log(
            actor=request.user,
            action="roles_assigned_to_user",
            module=AuditModuleChoices.USERS,
            request=request,
            additional_data={"target_user_id": str(user_id)},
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
        result = serializer.save()

        audit_log(
            actor=request.user,
            action="role_assigned_to_users",
            module=AuditModuleChoices.USERS,
            request=request,
            additional_data={"role_id": request.data.get("role_id") or role_id},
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
        serializer.is_valid(raise_exception=True)
        result = serializer.save()

        audit_log(
            actor=request.user,
            action="permissions_assigned_to_role",
            module=AuditModuleChoices.ROLES,
            request=request,
            additional_data={"role_id": str(role_id)},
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
        serializer.is_valid(raise_exception=True)
        result = serializer.save()

        audit_log(
            actor=request.user,
            action="permission_assigned_to_roles",
            module=AuditModuleChoices.ROLES,
            request=request,
            additional_data={
                "permission_id": request.data.get("permission_id") or permission_id,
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
