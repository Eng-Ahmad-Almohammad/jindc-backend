"""Read-only endpoints for the centralized audit trail."""

from __future__ import annotations

import logging

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response

from audit.filters import AuditLogFilter
from audit.models import AuditLog
from audit.serializers import AuditLogDetailSerializer, AuditLogListSerializer
from identity.permissions import HasPermissionWithContext

logger = logging.getLogger(__name__)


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

    def list(
        self: "AuditLogListView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """List audit logs and emit a compact access summary."""
        response = super().list(request, *args, **kwargs)
        payload = response.data if isinstance(response.data, dict) else {}
        results = payload.get("results", []) if isinstance(payload, dict) else []
        logger.info(
            "Audit log list retrieved",
            extra={
                "event": "audit.log.list.retrieved",
                "result_count": len(results),
                "has_next_page": (
                    bool(payload.get("next")) if isinstance(payload, dict) else False
                ),
                "module_filter": request.query_params.get("module"),
                "action_filter": request.query_params.get("action"),
                "search_filter": request.query_params.get("search"),
            },
        )
        return response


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

    def retrieve(
        self: "AuditLogDetailView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Retrieve a single audit log and emit a compact access summary."""
        response = super().retrieve(request, *args, **kwargs)
        log_id = kwargs.get("id")
        logger.info(
            "Audit log detail retrieved",
            extra={
                "event": "audit.log.detail.retrieved",
                "audit_log_id": str(log_id),
            },
        )
        return response
