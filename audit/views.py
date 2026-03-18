"""Read-only endpoints for the centralized audit trail."""

from __future__ import annotations

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import BasePermission

from audit.filters import AuditLogFilter
from audit.models import AuditLog
from audit.serializers import AuditLogDetailSerializer, AuditLogListSerializer
from identity.permissions import HasPermissionWithContext


class AuditLogListView(ListAPIView):
    """List audit log entries (read-only)."""

    queryset = AuditLog.objects.select_related("actor", "content_type").all()
    serializer_class = AuditLogListSerializer
    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = AuditLogFilter
    ordering = ["-timestamp"]

    def get_permissions(self: "AuditLogListView") -> list[BasePermission]:
        """Require audit read permission in EMPLOYEE context."""
        return [
            HasPermissionWithContext(
                "audit.auditlog.read_auditlog",
                access_context="EMPLOYEE",
            ),
        ]


class AuditLogDetailView(RetrieveAPIView):
    """Retrieve a single audit log entry (read-only)."""

    queryset = AuditLog.objects.select_related("actor", "content_type").all()
    serializer_class = AuditLogDetailSerializer
    lookup_field = "id"

    def get_permissions(self: "AuditLogDetailView") -> list[BasePermission]:
        """Require audit read permission in EMPLOYEE context."""
        return [
            HasPermissionWithContext(
                "audit.auditlog.read_auditlog",
                access_context="EMPLOYEE",
            ),
        ]
