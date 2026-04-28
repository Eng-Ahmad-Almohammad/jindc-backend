"""Views for notifications APIs."""

from __future__ import annotations

import logging

from django.db.models import QuerySet
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView, RetrieveUpdateAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from notifications.models import DeviceToken, Notification, NotificationPreference
from notifications.serializers import (
    DeviceTokenRegisterSerializer,
    DeviceTokenUnregisterSerializer,
    NotificationMarkReadSerializer,
    NotificationPreferenceSerializer,
    NotificationSerializer,
)
from notifications.services import get_user_preferences

logger = logging.getLogger(__name__)


class NotificationPagination(LimitOffsetPagination):
    """Pagination for notifications list."""

    default_limit = 10
    max_limit = 100


class NotificationListView(ListAPIView):
    """List authenticated user's notifications."""

    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = NotificationPagination
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["is_read", "notification_type"]

    def get_queryset(self: NotificationListView) -> QuerySet:
        """Return optimized queryset for user notifications."""
        return (
            Notification.objects.filter(user=self.request.user)
            .select_related("user", "content_type")
            .order_by("-created_at")
        )


class NotificationDetailView(RetrieveAPIView):
    """Retrieve one notification."""

    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self: NotificationDetailView) -> QuerySet:
        """Restrict to current user."""
        return Notification.objects.filter(user=self.request.user).select_related(
            "user",
            "content_type",
        )


class NotificationMarkReadView(APIView):
    """Mark selected notifications as read."""

    permission_classes = [IsAuthenticated]

    def post(self: NotificationMarkReadView, request: Request) -> Response:
        """Mark notifications as read."""
        serializer = NotificationMarkReadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        validated = serializer.validated_data

        queryset = Notification.objects.filter(user=request.user, is_read=False)
        if validated.get("mark_all"):
            selected = queryset
        else:
            ids = validated.get("notification_ids") or []
            selected = queryset.filter(id__in=ids)

        updated_count = selected.update(
            is_read=True,
            read_at=timezone.now(),
            updated_at=timezone.now(),
        )
        logger.info(
            "Notifications marked as read",
            extra={
                "event": "notifications.mark_read.completed",
                "user_id": str(request.user.id),
                "mark_all": bool(validated.get("mark_all")),
                "updated_count": updated_count,
            },
        )
        return Response({"updated": updated_count})


class UnreadNotificationCountView(APIView):
    """Return unread in-app notification count for polling clients."""

    permission_classes = [IsAuthenticated]

    def get(self: UnreadNotificationCountView, request: Request) -> Response:
        """Get unread count."""
        count = Notification.objects.filter(
            user=request.user,
            is_read=False,
        ).count()
        logger.info(
            "Unread notification count retrieved",
            extra={
                "event": "notifications.unread_count.retrieved",
                "user_id": str(request.user.id),
                "unread_count": count,
            },
        )
        return Response({"count": count})


class NotificationPreferencesView(RetrieveUpdateAPIView):
    """Get and update the current user's notification preferences."""

    serializer_class = NotificationPreferenceSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self: NotificationPreferencesView) -> NotificationPreference | None:
        """Get or create current user preferences."""
        return get_user_preferences(self.request.user)


class DeviceTokenView(APIView):
    """Register (upsert) or unregister FCM device tokens."""

    permission_classes = [IsAuthenticated]

    def post(self: DeviceTokenView, request: Request) -> Response:
        """Upsert device token for the authenticated user."""
        serializer = DeviceTokenRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        _, created = DeviceToken.objects.update_or_create(
            token=data["token"],
            defaults={
                "user": request.user,
                "platform": data["platform"],
                "is_active": True,
            },
        )
        logger.info(
            "Device token upserted",
            extra={
                "event": "notifications.device_token.upserted",
                "user_id": str(request.user.id),
                "platform": data["platform"],
                "created": created,
            },
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    def delete(self: DeviceTokenView, request: Request) -> Response:
        """Mark a device token inactive (logout / token refresh invalidation)."""
        serializer = DeviceTokenUnregisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated_count = DeviceToken.objects.filter(
            user=request.user,
            token=serializer.validated_data["token"],
        ).update(is_active=False)
        logger.info(
            "Device token deactivated",
            extra={
                "event": "notifications.device_token.deactivated",
                "user_id": str(request.user.id),
                "updated_count": updated_count,
            },
        )
        return Response(status=status.HTTP_204_NO_CONTENT)
