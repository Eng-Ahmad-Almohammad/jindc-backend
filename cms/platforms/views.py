"""Views for CMS platforms endpoints."""

import logging

from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from cms.platforms.models import Platform
from cms.platforms.serializers import PlatformAdminSerializer, PlatformSerializer
from identity.permissions import HasPermissionWithContext

logger = logging.getLogger(__name__)


class PlatformListView(ListAPIView):
    """Public list view for platforms.

    - GET /platforms/ -> list all platforms
    """

    serializer_class = PlatformSerializer
    permission_classes = [AllowAny]
    queryset = Platform.objects.all().order_by("-created_at")


class PlatformAdminListCreateView(APIView):
    """Admin list + create for platforms (for frontend admin UI)."""

    serializer_class = PlatformAdminSerializer

    def get_permissions(self: "PlatformAdminListCreateView") -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "POST":
            return [
                HasPermissionWithContext(
                    "cms.platform.write_platform",
                    access_context="EMPLOYEE",
                ),
            ]
        # GET doesn't require permission since public endpoints are open
        return []

    def get(self: "PlatformAdminListCreateView", request: Request) -> Response:
        """List all platforms (admin)."""
        qs = Platform.objects.all().order_by("-created_at")
        data = self.serializer_class(qs, many=True).data
        logger.info(
            "Platform list retrieved",
            extra={
                "event": "cms.platform.list.retrieved",
                "result_count": len(data),
            },
        )
        return Response(data)

    def post(self: "PlatformAdminListCreateView", request: Request) -> Response:
        """Create a new platform (admin)."""
        serializer = self.serializer_class(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        logger.info(
            "Platform created",
            extra={
                "event": "cms.platform.created",
                "platform_id": str(obj.id),
            },
        )

        audit_log(
            actor=request.user,
            action="created",
            module=AuditModuleChoices.PLATFORMS,
            request=request,
            data_after=build_audit_snapshot(obj),
            content_object=obj,
        )

        return Response(self.serializer_class(obj).data, status=status.HTTP_201_CREATED)


class PlatformAdminDetailView(RetrieveUpdateDestroyAPIView):
    """Admin retrieve/update/delete for a platform (for frontend admin UI)."""

    serializer_class = PlatformAdminSerializer
    queryset = Platform.objects.all()

    def get_permissions(self: "PlatformAdminDetailView") -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "GET":
            # GET doesn't require permission since public endpoints are open
            return []
        return [
            HasPermissionWithContext(
                "cms.platform.write_platform",
                access_context="EMPLOYEE",
            ),
        ]

    def perform_update(
        self: "PlatformAdminDetailView",
        serializer: PlatformAdminSerializer,
    ) -> None:
        """Update platform and log audit event."""
        _snapshot_before = build_audit_snapshot(serializer.instance)
        serializer.save()
        _db, _da = diff_snapshots(
            _snapshot_before,
            build_audit_snapshot(serializer.instance),
        )
        logger.info(
            "Platform updated",
            extra={
                "event": "cms.platform.updated",
                "platform_id": str(serializer.instance.id),
                "changed_fields_count": len(_da),
            },
        )
        audit_log(
            actor=self.request.user,
            action="updated",
            module=AuditModuleChoices.PLATFORMS,
            request=self.request,
            data_before=_db,
            data_after=_da,
            content_object=serializer.instance,
        )

    def perform_destroy(self: "PlatformAdminDetailView", instance: Platform) -> None:
        """Delete platform and log audit event."""
        _snapshot_before = build_audit_snapshot(instance)
        logger.info(
            "Platform deleted",
            extra={
                "event": "cms.platform.deleted",
                "platform_id": str(instance.id),
            },
        )
        audit_log(
            actor=self.request.user,
            action="deleted",
            module=AuditModuleChoices.PLATFORMS,
            request=self.request,
            data_before=_snapshot_before,
            content_object=instance,
        )
        instance.delete()
