"""Views for CMS help center endpoints."""

import logging

from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from cms.help_center.models import HelpCenter
from cms.help_center.serializers import HelpCenterAdminSerializer, HelpCenterSerializer
from cms.help_center.tasks import delete_file_from_storage
from identity.permissions import HasPermissionWithContext

logger = logging.getLogger(__name__)


class HelpCenterListView(ListAPIView):
    """Public list view for help center.

    - GET /help-center/ -> list all help center entries
    """

    serializer_class = HelpCenterSerializer
    permission_classes = [AllowAny]
    pagination_class = LimitOffsetPagination
    queryset = HelpCenter.objects.all().order_by("-created_at")


class HelpCenterAdminListCreateView(APIView):
    """Admin list + create for help center (for frontend admin UI)."""

    serializer_class = HelpCenterAdminSerializer

    def get_permissions(self: "HelpCenterAdminListCreateView") -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "POST":
            return [
                HasPermissionWithContext(
                    "cms.helpcenter.write_helpcenter",
                    access_context="EMPLOYEE",
                ),
            ]
        # GET doesn't require permission since public endpoints are open
        return []

    def get(self: "HelpCenterAdminListCreateView", request: Request) -> Response:
        """List all help center entries (admin)."""
        qs = HelpCenter.objects.all().order_by("-created_at")
        data = self.serializer_class(qs, many=True).data
        logger.info(
            "Help center list retrieved",
            extra={
                "event": "cms.help_center.list.retrieved",
                "result_count": len(data),
            },
        )
        return Response(data)

    def post(self: "HelpCenterAdminListCreateView", request: Request) -> Response:
        """Create a new help center entry (admin)."""
        serializer = self.serializer_class(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        logger.info(
            "Help center entry created",
            extra={
                "event": "cms.help_center.created",
                "help_center_id": str(obj.id),
            },
        )

        audit_log(
            actor=request.user,
            action="created",
            module=AuditModuleChoices.HELP_CENTER,
            request=request,
            data_after=build_audit_snapshot(obj),
            content_object=obj,
        )

        return Response(self.serializer_class(obj).data, status=status.HTTP_201_CREATED)


class HelpCenterAdminDetailView(RetrieveUpdateDestroyAPIView):
    """Admin retrieve/update/delete for a help center entry (for frontend admin UI)."""

    serializer_class = HelpCenterAdminSerializer
    queryset = HelpCenter.objects.all()

    def get_permissions(self: "HelpCenterAdminDetailView") -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "GET":
            # GET doesn't require permission since public endpoints are open
            return []
        return [
            HasPermissionWithContext(
                "cms.helpcenter.write_helpcenter",
                access_context="EMPLOYEE",
            ),
        ]

    def update(
        self: "HelpCenterAdminDetailView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Update help center entry and delete old file if media_file changed."""
        instance = self.get_object()
        old_file_path = instance.media_file.name if instance.media_file else None
        _snapshot_before = build_audit_snapshot(instance)

        # Check if media_file is being updated (present in request data or files)
        is_updating_file = (
            "media_file" in request.data
            or "media_file" in request.FILES
            or request.data.get("media_file") is None  # Explicitly clearing the file
        )

        # Perform the update
        response = super().update(request, *args, **kwargs)

        instance.refresh_from_db()
        _db, _da = diff_snapshots(_snapshot_before, build_audit_snapshot(instance))
        audit_log(
            actor=request.user,
            action="updated",
            module=AuditModuleChoices.HELP_CENTER,
            request=request,
            data_before=_db,
            data_after=_da,
            content_object=instance,
        )

        # Only delete old file if a new file was provided and update was successful
        if is_updating_file and old_file_path:
            instance.refresh_from_db()
            new_file_path = instance.media_file.name if instance.media_file else None

            # If file changed (or was cleared), delete the old file asynchronously
            if old_file_path != new_file_path:
                delete_file_from_storage.delay(old_file_path)

        logger.info(
            "Help center entry updated",
            extra={
                "event": "cms.help_center.updated",
                "help_center_id": str(instance.id),
                "changed_fields_count": len(_da),
                "file_updated": bool(is_updating_file),
            },
        )

        return response

    def destroy(
        self: "HelpCenterAdminDetailView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Delete help center entry and delete associated file."""
        instance = self.get_object()
        file_path = instance.media_file.name if instance.media_file else None
        _snapshot_before = build_audit_snapshot(instance)

        audit_log(
            actor=request.user,
            action="deleted",
            module=AuditModuleChoices.HELP_CENTER,
            request=request,
            data_before=_snapshot_before,
            content_object=instance,
        )

        # Perform the delete
        response = super().destroy(request, *args, **kwargs)

        # Delete the file asynchronously
        if file_path:
            delete_file_from_storage.delay(file_path)

        logger.info(
            "Help center entry deleted",
            extra={
                "event": "cms.help_center.deleted",
                "help_center_id": str(instance.id),
                "had_file": bool(file_path),
            },
        )

        return response
