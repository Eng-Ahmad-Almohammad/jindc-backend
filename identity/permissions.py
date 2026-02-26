"""Permission classes for DRF views.

This module provides permission classes that work with all DRF view types:
- APIView
- GenericAPIView
- ViewSet (ModelViewSet, ReadOnlyModelViewSet, etc.)
- Function-based views with @api_view
- Custom actions in ViewSets
"""

from typing import Any, Optional

from django.conf import settings
from django.core.cache import cache
from rest_framework import permissions
from rest_framework.request import Request
from rest_framework.views import APIView

from identity.models import User, UserRole

# Cache timeout for user permissions (5 minutes)
PERMISSION_CACHE_TIMEOUT = 300


def get_user_permissions(user: User) -> set[str]:
    """Get all permission codes for a user.

    Permissions are cached to avoid repeated database queries.

    Args:
        user: The user to get permissions for

    Returns:
        Set of permission codes (e.g., {"content.create_topic", "content.view_topic"})
    """
    if not user or not user.is_authenticated:
        return set()

    # Superusers have all permissions
    if user.is_superuser:
        # Return a special marker that indicates "all permissions"
        # Individual permission checks will handle this
        return {"*"}

    cache_key = f"user_permissions_{user.id}"

    # Try to get from cache
    cached_permissions = cache.get(cache_key)
    if cached_permissions is not None:
        return set(cached_permissions)

    # Query database for permissions
    user_roles = (
        UserRole.objects.filter(
            user=user,
            role__is_active=True,
        )
        .select_related("role")
        .prefetch_related("role__role_permissions__permission")
    )

    # System admin role has all permissions (bypasses all permission checks)
    # Check if user has the "admin" role in the queried roles
    for user_role in user_roles:
        if user_role.role.name == "admin":
            # Return a special marker that indicates "all permissions"
            # Individual permission checks will handle this
            # Cache it for future requests
            cache.set(cache_key, ["*"], PERMISSION_CACHE_TIMEOUT)
            return {"*"}

    permission_codes = set()
    for user_role in user_roles:
        role_permissions = user_role.role.role_permissions.filter(
            permission__isnull=False,
        ).select_related("permission")
        for role_permission in role_permissions:
            permission_codes.add(role_permission.permission.code)

    # Cache the permissions
    cache.set(cache_key, list(permission_codes), PERMISSION_CACHE_TIMEOUT)

    return permission_codes


def invalidate_user_permissions_cache(user: User) -> None:
    """Invalidate the permissions cache for a user.

    Call this when:
    - User roles change
    - Role permissions change
    - User is updated

    Args:
        user: The user whose permissions cache should be invalidated
    """
    cache_key = f"user_permissions_{user.id}"
    cache.delete(cache_key)


def user_has_permission(user: User, permission_code: str) -> bool:
    """Check if a user has a specific permission.

    Supports hierarchical permissions: write permission implies read permission.
    For example, if user has "kpi.kpi.write_kpi", they also have "kpi.kpi.read_kpi".

    Args:
        user: The user to check
        permission_code: The permission code to check (e.g., "content.topic.read_topic")

    Returns:
        True if user has the permission, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    permissions_set = get_user_permissions(user)

    # Superusers have all permissions
    if "*" in permissions_set:
        return True

    # Direct permission check
    if permission_code in permissions_set:
        return True

    # Hierarchical check: if checking for read permission, also check write permission
    # write permission implies read permission
    # Format: <app>.<model>.read_<model> or <app>.<model>.write_<model>
    if ".read_" in permission_code:
        # Extract app and model from permission code
        # e.g., "kpi.kpi.read_kpi" -> app_model="kpi.kpi", model_name="kpi"
        parts = permission_code.rsplit(".read_", 1)
        if len(parts) == 2:
            app_model = parts[0]  # e.g., "kpi.kpi"
            model_name = parts[1]  # e.g., "kpi"
            write_permission = f"{app_model}.write_{model_name}"
            if write_permission in permissions_set:
                return True

    return False


def user_has_any_permission(user: User, *permission_codes: str) -> bool:
    """Check if a user has any of the specified permissions.

    Args:
        user: The user to check
        permission_codes: One or more permission codes to check

    Returns:
        True if user has at least one of the permissions, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    permissions_set = get_user_permissions(user)

    # Superusers have all permissions
    if "*" in permissions_set:
        return True

    return any(code in permissions_set for code in permission_codes)


def user_has_all_permissions(user: User, *permission_codes: str) -> bool:
    """Check if a user has all of the specified permissions.

    Args:
        user: The user to check
        permission_codes: One or more permission codes to check

    Returns:
        True if user has all of the permissions, False otherwise
    """
    if not user or not user.is_authenticated:
        return False

    permissions_set = get_user_permissions(user)

    # Superusers have all permissions
    if "*" in permissions_set:
        return True

    return all(code in permissions_set for code in permission_codes)


def get_access_context(request: Request) -> Optional[str]:
    """Get the access context from the request.

    The access context is set by AccessContextMiddleware and indicates
    whether the user is operating as CITIZEN or EMPLOYEE.

    Args:
        request: The request object

    Returns:
        "CITIZEN", "EMPLOYEE", or None if not set
    """
    return getattr(request, "access_context", None)


def get_users_with_permission(permission_code: str) -> list[User]:
    """Get all active users who have a specific permission.

    This function queries the permission system to find all users
    who have the specified permission through their roles.

    Args:
        permission_code: The permission code to check (e.g., "cms.feedback.create_feedback")

    Returns:
        List of User objects who have the permission
    """
    from identity.models import Permission, RolePermission, UserRole

    # Get the permission object
    try:
        permission = Permission.objects.get(code=permission_code)
    except Permission.DoesNotExist:
        return []

    # Get all roles that have this permission
    role_permissions = RolePermission.objects.filter(
        permission=permission,
        role__is_active=True,
    ).select_related("role")

    role_ids = [rp.role_id for rp in role_permissions]

    if not role_ids:
        return []

    # Get all users who have these roles
    user_roles = UserRole.objects.filter(
        role_id__in=role_ids,
        role__is_active=True,
    ).select_related("user")

    # Get unique active users
    user_ids = set()
    users = []
    for user_role in user_roles:
        user = user_role.user
        if user and user.is_active and user.id not in user_ids:
            user_ids.add(user.id)
            users.append(user)

    # Also include superusers (they have all permissions)
    superusers = User.objects.filter(is_superuser=True, is_active=True).exclude(
        id__in=user_ids,
    )
    users.extend(superusers)

    return users


class HasPermission(permissions.BasePermission):
    """Permission class that checks if user has a specific permission code.

    Usage:
        class MyView(APIView):
            permission_classes = [HasPermission("content.create_topic")]
    """

    def __init__(self: "HasPermission", permission_code: str) -> None:
        """Initialize permission with a permission code.

        Args:
            permission_code: The permission code to check (e.g., "content.create_topic")
        """
        self.permission_code = permission_code

    def has_permission(
        self: "HasPermission",
        request: Request,
        view: APIView,
    ) -> bool:
        """Check if user has the required permission.

        Args:
            request: The request object
            view: The view being accessed

        Returns:
            True if user has permission, False otherwise
        """
        # If permissions are disabled, allow all authenticated users
        if not getattr(settings, "ENABLE_PERMISSIONS", False):
            return True

        if not request.user or not request.user.is_authenticated:
            return False

        return user_has_permission(request.user, self.permission_code)

    def has_object_permission(
        self: "HasPermission",
        request: Request,
        view: APIView,
        obj: Any,
    ) -> bool:
        """Check object-level permission (same as has_permission by default).

        Args:
            request: The request object
            view: The view being accessed
            obj: The object being accessed

        Returns:
            True if user has permission, False otherwise
        """
        return self.has_permission(request, view)


class HasAnyPermission(permissions.BasePermission):
    """Permission class that checks if user has any of the specified permissions.

    Usage:
        class MyView(APIView):
            permission_classes = [
                HasAnyPermission("content.view_topic", "content.edit_topic")
            ]
    """

    def __init__(self: "HasAnyPermission", *permission_codes: str) -> None:
        """Initialize permission with multiple permission codes.

        Args:
            permission_codes: One or more permission codes to check
        """
        if not permission_codes:
            raise ValueError("At least one permission code must be provided")
        self.permission_codes = permission_codes

    def has_permission(
        self: "HasAnyPermission",
        request: Request,
        view: APIView,
    ) -> bool:
        """Check if user has any of the required permissions.

        Args:
            request: The request object
            view: The view being accessed

        Returns:
            True if user has at least one permission, False otherwise
        """
        # If permissions are disabled, allow all authenticated users
        if not getattr(settings, "ENABLE_PERMISSIONS", False):
            return True

        if not request.user or not request.user.is_authenticated:
            return False

        return user_has_any_permission(request.user, *self.permission_codes)

    def has_object_permission(
        self: "HasAnyPermission",
        request: Request,
        view: APIView,
        obj: Any,
    ) -> bool:
        """Check object-level permission (same as has_permission by default).

        Args:
            request: The request object
            view: The view being accessed
            obj: The object being accessed

        Returns:
            True if user has permission, False otherwise
        """
        return self.has_permission(request, view)


class HasAllPermissions(permissions.BasePermission):
    """Permission class that checks if user has all of the specified permissions.

    Usage:
        class MyView(APIView):
            permission_classes = [
                HasAllPermissions("content.view_topic", "content.publish_topic")
            ]
    """

    def __init__(self: "HasAllPermissions", *permission_codes: str) -> None:
        """Initialize permission with multiple permission codes.

        Args:
            permission_codes: One or more permission codes to check
        """
        if not permission_codes:
            raise ValueError("At least one permission code must be provided")
        self.permission_codes = permission_codes

    def has_permission(
        self: "HasAllPermissions",
        request: Request,
        view: APIView,
    ) -> bool:
        """Check if user has all of the required permissions.

        Args:
            request: The request object
            view: The view being accessed

        Returns:
            True if user has all permissions, False otherwise
        """
        # If permissions are disabled, allow all authenticated users
        if not getattr(settings, "ENABLE_PERMISSIONS", False):
            return True

        if not request.user or not request.user.is_authenticated:
            return False

        return user_has_all_permissions(request.user, *self.permission_codes)

    def has_object_permission(
        self: "HasAllPermissions",
        request: Request,
        view: APIView,
        obj: Any,
    ) -> bool:
        """Check object-level permission (same as has_permission by default).

        Args:
            request: The request object
            view: The view being accessed
            obj: The object being accessed

        Returns:
            True if user has permission, False otherwise
        """
        return self.has_permission(request, view)


class HasAccessContext(permissions.BasePermission):
    """Permission class that checks if user's access context matches required context.

    Usage:
        class EmployeeOnlyView(APIView):
            permission_classes = [
                IsAuthenticated,
                HasAccessContext("EMPLOYEE")
            ]
    """

    def __init__(self: "HasAccessContext", required_context: str) -> None:
        """Initialize permission with required access context.

        Args:
            required_context: Required access context ("CITIZEN" or "EMPLOYEE")
        """
        if required_context not in ("CITIZEN", "EMPLOYEE"):
            raise ValueError(
                f"Invalid access context: {required_context}. Must be 'CITIZEN' or 'EMPLOYEE'",
            )
        self.required_context = required_context

    def has_permission(
        self: "HasAccessContext",
        request: Request,
        view: APIView,
    ) -> bool:
        """Check if user's access context matches required context.

        Args:
            request: The request object
            view: The view being accessed

        Returns:
            True if access context matches, False otherwise
        """
        # If permissions are disabled, allow all authenticated users
        if not getattr(settings, "ENABLE_PERMISSIONS", False):
            return True
        if not request.user or not request.user.is_authenticated:
            return False

        access_context = get_access_context(request)
        return access_context == self.required_context

    def has_object_permission(
        self: "HasAccessContext",
        request: Request,
        view: APIView,
        obj: Any,
    ) -> bool:
        """Check object-level permission (same as has_permission by default).

        Args:
            request: The request object
            view: The view being accessed
            obj: The object being accessed

        Returns:
            True if access context matches, False otherwise
        """
        return self.has_permission(request, view)


class HasPermissionWithContext(permissions.BasePermission):
    """Permission class that combines permission check with access context check.

    Usage:
        class EmployeeContentEditor(APIView):
            permission_classes = [
                HasPermissionWithContext(
                    "content.create_topic",
                    access_context="EMPLOYEE"
                )
            ]
    """

    def __init__(
        self: "HasPermissionWithContext",
        permission_code: str,
        access_context: Optional[str] = None,
    ) -> None:
        """Initialize permission with permission code and optional access context.

        Args:
            permission_code: The permission code to check
            access_context: Optional access context requirement ("CITIZEN" or "EMPLOYEE")
        """
        self.permission_code = permission_code
        if access_context and access_context not in ("CITIZEN", "EMPLOYEE"):
            raise ValueError(
                f"Invalid access context: {access_context}. Must be 'CITIZEN' or 'EMPLOYEE'",
            )
        self.access_context = access_context

    def has_permission(
        self: "HasPermissionWithContext",
        request: Request,
        view: APIView,
    ) -> bool:
        """Check if user has permission and matches access context.

        Args:
            request: The request object
            view: The view being accessed

        Returns:
            True if user has permission and context matches, False otherwise
        """
        # If permissions are disabled, allow all authenticated users
        if not getattr(settings, "ENABLE_PERMISSIONS", False):
            return True

        if not request.user or not request.user.is_authenticated:
            return False

        # Check permission
        if not user_has_permission(request.user, self.permission_code):
            return False

        # Check access context if required
        if self.access_context:
            access_context = get_access_context(request)
            if access_context != self.access_context:
                return False

        return True

    def has_object_permission(
        self: "HasPermissionWithContext",
        request: Request,
        view: APIView,
        obj: Any,
    ) -> bool:
        """Check object-level permission (same as has_permission by default).

        Args:
            request: The request object
            view: The view being accessed
            obj: The object being accessed

        Returns:
            True if user has permission and context matches, False otherwise
        """
        return self.has_permission(request, view)


class ModelPermission(permissions.BasePermission):
    """Permission class that automatically determines permission code based on view action.

    Uses read/write permission model (GitHub-style):
    - Read operations (list, retrieve) → <app>.<model>.read_<model>
    - Write operations (create, update, delete) → <app>.<model>.write_<model>

    Write permission implies read permission (hierarchical).

    Automatically maps DRF view actions to permission codes:
    - list → <app>.<model>.read_<model>
    - retrieve → <app>.<model>.read_<model>
    - create → <app>.<model>.write_<model>
    - update → <app>.<model>.write_<model>
    - partial_update → <app>.<model>.write_<model>
    - destroy → <app>.<model>.write_<model>

    Usage:
        class TopicViewSet(ModelViewSet):
            permission_classes = [ModelPermission]
            queryset = Topic.objects.all()
    """

    # Default action to permission mapping (read/write model)
    DEFAULT_ACTION_MAP = {
        "list": "read",
        "retrieve": "read",
        "create": "write",
        "update": "write",
        "partial_update": "write",
        "destroy": "write",
    }

    def has_permission(
        self: "ModelPermission",
        request: Request,
        view: APIView,
    ) -> bool:
        """Check if user has permission for the view action.

        Args:
            request: The request object
            view: The view being accessed

        Returns:
            True if user has permission, False otherwise
        """
        # If permissions are disabled, allow all authenticated users
        if not getattr(settings, "ENABLE_PERMISSIONS", False):
            return True

        if not request.user or not request.user.is_authenticated:
            return False

        # Get permission code for this action
        permission_code = self._get_permission_code(request, view)
        if not permission_code:
            # If no permission code can be determined, deny access
            return False

        return user_has_permission(request.user, permission_code)

    def has_object_permission(
        self: "ModelPermission",
        request: Request,
        view: APIView,
        obj: Any,
    ) -> bool:
        """Check object-level permission.

        By default, uses the same permission check as has_permission.
        Override in subclasses for custom object-level logic.

        Args:
            request: The request object
            view: The view being accessed
            obj: The object being accessed

        Returns:
            True if user has permission, False otherwise
        """
        return self.has_permission(request, view)

    def _get_permission_code(
        self: "ModelPermission",
        request: Request,
        view: APIView,
    ) -> Optional[str]:
        """Get the permission code for the current view action.

        Args:
            request: The request object
            view: The view being accessed

        Returns:
            Permission code or None if cannot be determined
        """
        # Get action from view
        action = getattr(view, "action", None)
        if not action:
            # For APIView, try to determine from request method
            action = request.method.lower()

        # Check if view has custom permission_map
        permission_map = getattr(view, "permission_map", None)
        if permission_map and action in permission_map:
            return permission_map[action]

        # Use default action mapping
        permission_action = self.DEFAULT_ACTION_MAP.get(action, action)

        # Get model info from view
        app_label, model_name = self._get_model_info(view)
        if not app_label or not model_name:
            return None

        # Build permission code: <app>.<model>.<action>_<model>
        # e.g., "content.topic.read_topic" or "content.topic.write_topic"
        return f"{app_label}.{model_name}.{permission_action}_{model_name}"

    def _get_model_info(
        self: "ModelPermission",
        view: APIView,
    ) -> tuple[Optional[str], Optional[str]]:
        """Get app label and model name from view.

        Args:
            view: The view being accessed

        Returns:
            Tuple of (app_label, model_name) or (None, None) if cannot be determined
        """
        # Try to get from queryset
        queryset = getattr(view, "queryset", None)
        if queryset is not None:
            model = queryset.model
            return (model._meta.app_label, model._meta.model_name)

        # Try to get from serializer
        serializer_class = getattr(view, "serializer_class", None)
        if serializer_class is not None:
            meta = getattr(serializer_class, "Meta", None)
            if meta:
                model = getattr(meta, "model", None)
                if model:
                    return (model._meta.app_label, model._meta.model_name)

        return (None, None)


class ReadOnlyModelPermission(ModelPermission):
    """Permission class that allows read operations without permission, but requires permission for write operations.

    Usage:
        class TopicViewSet(ModelViewSet):
            permission_classes = [ReadOnlyModelPermission]
            # GET requests allowed for all authenticated users
            # POST/PUT/DELETE require permissions
    """

    def has_permission(
        self: "ReadOnlyModelPermission",
        request: Request,
        view: APIView,
    ) -> bool:
        """Check if user has permission for the view action.

        Read operations (GET, HEAD, OPTIONS) are allowed for all authenticated users.
        Write operations require permissions.

        Args:
            request: The request object
            view: The view being accessed

        Returns:
            True if user has permission, False otherwise
        """
        # If permissions are disabled, allow all authenticated users
        if not getattr(settings, "ENABLE_PERMISSIONS", False):
            return True

        if not request.user or not request.user.is_authenticated:
            return False

        # Allow read operations for all authenticated users
        if request.method in permissions.SAFE_METHODS:
            return True

        # Check permission for write operations
        return super().has_permission(request, view)


class ObjectPermission(permissions.BasePermission):
    """Base class for object-level permissions.

    Subclasses should override has_object_permission to implement custom logic.

    Usage:
        class TopicViewSet(ModelViewSet):
            permission_classes = [ObjectPermission]

            def has_object_permission(self, request, view, obj):
                # Custom logic, e.g., only author can edit
                if view.action == "update":
                    return obj.author == request.user
                return True
    """

    def has_permission(
        self: "ObjectPermission",
        request: Request,
        view: APIView,
    ) -> bool:
        """Check view-level permission.

        By default, allows all authenticated users.
        Override in subclasses for custom logic.

        Args:
            request: The request object
            view: The view being accessed

        Returns:
            True if user is authenticated, False otherwise
        """
        return request.user and request.user.is_authenticated

    def has_object_permission(
        self: "ObjectPermission",
        request: Request,
        view: APIView,
        obj: Any,
    ) -> bool:
        """Check object-level permission.

        Subclasses should override this method.

        Args:
            request: The request object
            view: The view being accessed
            obj: The object being accessed

        Returns:
            True if user has permission, False otherwise
        """
        # Default: check if view has custom has_object_permission method
        if hasattr(view, "has_object_permission"):
            return view.has_object_permission(request, view, obj)

        # Default: allow if user is authenticated
        return request.user and request.user.is_authenticated
