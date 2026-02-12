"""Custom permissions for KPI model."""

from typing import Any

from rest_framework import permissions
from rest_framework.request import Request
from rest_framework.views import APIView


class IsOwnerOrReadOnly(permissions.BasePermission):
    """Custom permission to only allow owners of an object to edit it."""

    def has_permission(
        self: "IsOwnerOrReadOnly",
        request: Request,
        view: APIView,
    ) -> bool:
        """Check if user is authenticated and has read permission."""
        if request.method in permissions.SAFE_METHODS:
            return True

        return request.user.is_authenticated

    def has_object_permission(
        self: "IsOwnerOrReadOnly",
        request: Request,
        view: APIView,
        obj: Any,
    ) -> bool:
        """Check if user is owner of the object or has read permission."""
        print(obj.created_by)
        # Read permissions are allowed to any request,
        # so we'll always allow GET, HEAD or OPTIONS requests.
        if request.method in permissions.SAFE_METHODS:
            return True

        # Write permissions are only allowed to the owner of the snippet.
        return obj.created_by == request.user
