"""Examples of using permission classes in different DRF view types.

This file demonstrates how to use the permission system with various DRF view types.
These are examples only - do not import or use this file in production code.
"""

# Example 1: APIView with HasPermission
from typing import Any, Optional

from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.generics import ListCreateAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet, ReadOnlyModelViewSet

from identity.permissions import (
    HasAccessContext,
    HasAnyPermission,
    HasPermission,
    HasPermissionWithContext,
    ModelPermission,
    ObjectPermission,
    ReadOnlyModelPermission,
    user_has_any_permission,
    user_has_permission,
)


class TopicCreateView(APIView):
    """Example: APIView with single permission check."""

    permission_classes = [HasPermission("content.create_topic")]

    def post(self: "TopicCreateView", request: Request) -> None:
        """Post method for TopicCreateView."""
        # Only users with "content.create_topic" permission can access
        pass


# Example 2: APIView with HasAnyPermission


class TopicEditorView(APIView):
    """Example: APIView with multiple permissions (any)."""

    permission_classes = [
        HasAnyPermission("content.create_topic", "content.update_topic"),
    ]

    def post(self: "TopicEditorView", request: Request) -> None:
        """Post method for TopicEditorView."""
        # Users with either permission can access
        pass


# Example 3: ModelViewSet with ModelPermission


class TopicViewSet(ModelViewSet):
    """Example: ModelViewSet with automatic permission mapping."""

    permission_classes = [ModelPermission]
    queryset = None  # Set your queryset
    serializer_class = None  # Set your serializer

    # Automatically checks:
    # - GET /topics/ → "content.topic.list_topic"
    # - POST /topics/ → "content.topic.create_topic"
    # - GET /topics/{id}/ → "content.topic.view_topic"
    # - PUT /topics/{id}/ → "content.topic.update_topic"
    # - DELETE /topics/{id}/ → "content.topic.delete_topic"


# Example 4: ModelViewSet with custom permission mapping
class TopicViewSetWithCustomMapping(ModelViewSet):
    """Example: ModelViewSet with custom permission codes."""

    permission_classes = [ModelPermission]
    queryset = None
    serializer_class = None

    # Custom permission mapping
    permission_map = {
        "list": "content.view_topic",  # Use "view" instead of "list"
        "create": "content.create_topic",
        "retrieve": "content.view_topic",
        "update": "content.update_topic",
        "partial_update": "content.update_topic",
        "destroy": "content.delete_topic",
        "publish": "content.publish_topic",  # Custom action
    }


# Example 5: ModelViewSet with custom action permissions


class TopicViewSetWithCustomAction(ModelViewSet):
    """Example: ModelViewSet with custom action requiring different permission."""

    permission_classes = [ModelPermission]
    queryset = None
    serializer_class = None

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[HasPermission("content.publish_topic")],
    )
    def publish(
        self: "TopicViewSetWithCustomAction",
        request: Request,
        pk: Optional[int] = None,
    ) -> Response:
        """Publish a topic - requires publish permission."""
        topic = self.get_object()
        topic.is_published = True
        topic.save()
        return Response({"status": "published"})


# Example 6: ReadOnlyModelViewSet with ReadOnlyModelPermission


class TopicReadOnlyViewSet(ReadOnlyModelViewSet):
    """Example: Read-only ViewSet - GET allowed, POST/PUT/DELETE require permissions."""

    permission_classes = [ReadOnlyModelPermission]
    queryset = None
    serializer_class = None

    # GET requests allowed for all authenticated users
    # POST/PUT/DELETE would require permissions (but not available in ReadOnlyModelViewSet)


# Example 7: GenericAPIView with ModelPermission


class TopicListCreateView(ListCreateAPIView):
    """Example: GenericAPIView with automatic permissions."""

    permission_classes = [ModelPermission]
    queryset = None
    serializer_class = None

    # Automatically checks:
    # - GET → "content.topic.list_topic"
    # - POST → "content.topic.create_topic"


# Example 8: Function-based view with permission


@api_view(["GET"])
@permission_classes([HasPermission("content.view_topic")])
def topic_detail(request: Request, pk: int) -> None:
    """Example: Function-based view with permission check."""
    # Only users with "content.view_topic" permission can access
    pass


# Example 9: View with access context check


class EmployeeOnlyView(APIView):
    """Example: View that requires EMPLOYEE access context."""

    permission_classes = [IsAuthenticated, HasAccessContext("EMPLOYEE")]

    def get(self: "EmployeeOnlyView", request: Request) -> None:
        """Get method for EmployeeOnlyView."""
        # Only employees can access
        pass


# Example 10: View with permission and context check


class EmployeeContentEditor(APIView):
    """Example: View that requires permission AND access context."""

    permission_classes = [
        HasPermissionWithContext(
            "content.create_topic",
            access_context="EMPLOYEE",
        ),
    ]

    def post(self: "EmployeeContentEditor", request: Request) -> None:
        """Post method for EmployeeContentEditor."""
        # Only employees with "content.create_topic" permission can access
        pass


class ComplexPermissionView(APIView):
    """Example: View with multiple permission requirements."""

    permission_classes = [
        IsAuthenticated,
        HasPermission("content.create_topic"),
        HasAccessContext("EMPLOYEE"),
    ]

    def post(self: "ComplexPermissionView", request: Request) -> None:
        """Post method for ComplexPermissionView."""
        # User must be:
        # - Authenticated
        # - Have "content.create_topic" permission
        # - Have EMPLOYEE access context
        pass


# Example 12: Object-level permissions


class TopicViewSetWithObjectPermission(ModelViewSet):
    """Example: ViewSet with object-level permission checks."""

    permission_classes = [ObjectPermission]
    queryset = None
    serializer_class = None

    def has_object_permission(
        self: "TopicViewSetWithObjectPermission",
        request: Request,
        view: APIView,
        obj: Any,
    ) -> bool:
        """Check if user can perform action on this specific object."""
        # Example: Only author can edit their own topics
        if view.action in ("update", "partial_update", "destroy"):
            return obj.author == request.user

        # Anyone can view
        return True


# Example 13: Using permission helper functions in views


class TopicViewWithHelperCheck(APIView):
    """Example: Using permission helper functions for conditional logic."""

    permission_classes = [IsAuthenticated]

    def get(self: "TopicViewWithHelperCheck", request: Request) -> Response:
        """Get method for TopicViewWithHelperCheck."""
        # Check permissions in view logic
        if user_has_permission(request.user, "content.create_topic"):
            # User can create topics
            pass

        if user_has_any_permission(
            request.user,
            "content.update_topic",
            "content.delete_topic",
        ):
            # User can update or delete topics
            pass

        return Response({"data": "..."})
