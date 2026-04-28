"""Views for CMS social media endpoints."""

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
from cms.social_media.models import SocialMedia
from cms.social_media.serializers import SocialMediaAdminSerializer, SocialMediaSerializer
from identity.permissions import HasPermissionWithContext

logger = logging.getLogger(__name__)


class SocialMediaListView(ListAPIView):
    """Public list view for social media.

    - GET /social-media/ -> list all social media
    """

    serializer_class = SocialMediaSerializer
    permission_classes = [AllowAny]
    queryset = SocialMedia.objects.all().order_by("-created_at")


class SocialMediaAdminListCreateView(APIView):
    """Admin list + create for social media (for frontend admin UI)."""

    serializer_class = SocialMediaAdminSerializer

    def get_permissions(self: "SocialMediaAdminListCreateView") -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "POST":
            return [
                HasPermissionWithContext(
                    "cms.socialmedia.write_socialmedia",
                    access_context="EMPLOYEE",
                ),
            ]
        # GET doesn't require permission since public endpoints are open
        return []

    def get(self: "SocialMediaAdminListCreateView", request: Request) -> Response:
        """List all social media (admin)."""
        qs = SocialMedia.objects.all().order_by("-created_at")
        data = self.serializer_class(qs, many=True).data
        logger.info(
            "Social media list retrieved",
            extra={
                "event": "cms.social_media.list.retrieved",
                "result_count": len(data),
            },
        )
        return Response(data)

    def post(self: "SocialMediaAdminListCreateView", request: Request) -> Response:
        """Create a new social media (admin)."""
        serializer = self.serializer_class(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        logger.info(
            "Social media created",
            extra={
                "event": "cms.social_media.created",
                "social_media_id": str(obj.id),
            },
        )

        audit_log(
            actor=request.user,
            action="created",
            module=AuditModuleChoices.SOCIAL_MEDIA,
            request=request,
            data_after=build_audit_snapshot(obj),
            content_object=obj,
        )

        return Response(self.serializer_class(obj).data, status=status.HTTP_201_CREATED)


class SocialMediaAdminDetailView(RetrieveUpdateDestroyAPIView):
    """Admin retrieve/update/delete for a social media (for frontend admin UI)."""

    serializer_class = SocialMediaAdminSerializer
    queryset = SocialMedia.objects.all()

    def get_permissions(self: "SocialMediaAdminDetailView") -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "GET":
            # GET doesn't require permission since public endpoints are open
            return []
        return [
            HasPermissionWithContext(
                "cms.socialmedia.write_socialmedia",
                access_context="EMPLOYEE",
            ),
        ]

    def perform_update(
        self: "SocialMediaAdminDetailView",
        serializer: SocialMediaAdminSerializer,
    ) -> None:
        """Update social media and log audit event."""
        _snapshot_before = build_audit_snapshot(serializer.instance)
        serializer.save()
        _db, _da = diff_snapshots(
            _snapshot_before,
            build_audit_snapshot(serializer.instance),
        )
        logger.info(
            "Social media updated",
            extra={
                "event": "cms.social_media.updated",
                "social_media_id": str(serializer.instance.id),
                "changed_fields_count": len(_da),
            },
        )
        audit_log(
            actor=self.request.user,
            action="updated",
            module=AuditModuleChoices.SOCIAL_MEDIA,
            request=self.request,
            data_before=_db,
            data_after=_da,
            content_object=serializer.instance,
        )

    def perform_destroy(
        self: "SocialMediaAdminDetailView",
        instance: SocialMedia,
    ) -> None:
        """Delete social media and log audit event."""
        _snapshot_before = build_audit_snapshot(instance)
        logger.info(
            "Social media deleted",
            extra={
                "event": "cms.social_media.deleted",
                "social_media_id": str(instance.id),
            },
        )
        audit_log(
            actor=self.request.user,
            action="deleted",
            module=AuditModuleChoices.SOCIAL_MEDIA,
            request=self.request,
            data_before=_snapshot_before,
            content_object=instance,
        )
        instance.delete()
