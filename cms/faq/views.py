"""Views for CMS FAQ endpoints."""

import logging

from rest_framework.generics import ListAPIView, ListCreateAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import AllowAny, BasePermission

from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from cms.faq.models import FAQ
from cms.faq.serializers import FAQAdminSerializer, FAQSerializer
from identity.permissions import HasPermissionWithContext

logger = logging.getLogger(__name__)


class FAQListView(ListAPIView):
    """Public list view for FAQ.

    - GET /faq/ -> list all FAQs
    """

    serializer_class = FAQSerializer
    pagination_class = LimitOffsetPagination
    permission_classes = [AllowAny]
    queryset = FAQ.objects.all().order_by("-created_at")


class FAQAdminListCreateView(ListCreateAPIView):
    """Admin list + create for FAQ (for frontend admin UI)."""

    serializer_class = FAQAdminSerializer
    pagination_class = LimitOffsetPagination
    queryset = FAQ.objects.all().order_by("-created_at")

    def get_permissions(self: "FAQAdminListCreateView") -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "POST":
            return [
                HasPermissionWithContext(
                    "cms.faq.write_faq",
                    access_context="EMPLOYEE",
                ),
            ]
        # GET doesn't require permission since public endpoints are open
        return []

    def perform_create(
        self: "FAQAdminListCreateView",
        serializer: FAQAdminSerializer,
    ) -> None:
        """Create FAQ and log audit event."""
        obj = serializer.save()
        logger.info(
            "FAQ created",
            extra={
                "event": "cms.faq.created",
                "faq_id": str(obj.id),
            },
        )
        audit_log(
            actor=self.request.user,
            action="created",
            module=AuditModuleChoices.FAQ,
            request=self.request,
            data_after=build_audit_snapshot(obj),
            content_object=obj,
        )


class FAQAdminDetailView(RetrieveUpdateDestroyAPIView):
    """Admin retrieve/update/delete for a FAQ (for frontend admin UI)."""

    serializer_class = FAQAdminSerializer
    queryset = FAQ.objects.all()

    def get_permissions(self: "FAQAdminDetailView") -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "GET":
            # GET doesn't require permission since public endpoints are open
            return []
        return [
            HasPermissionWithContext(
                "cms.faq.write_faq",
                access_context="EMPLOYEE",
            ),
        ]

    def perform_update(
        self: "FAQAdminDetailView",
        serializer: FAQAdminSerializer,
    ) -> None:
        """Update FAQ and log audit event."""
        _snapshot_before = build_audit_snapshot(serializer.instance)
        serializer.save()
        _db, _da = diff_snapshots(
            _snapshot_before,
            build_audit_snapshot(serializer.instance),
        )
        logger.info(
            "FAQ updated",
            extra={
                "event": "cms.faq.updated",
                "faq_id": str(serializer.instance.id),
                "changed_fields_count": len(_da),
            },
        )
        audit_log(
            actor=self.request.user,
            action="updated",
            module=AuditModuleChoices.FAQ,
            request=self.request,
            data_before=_db,
            data_after=_da,
            content_object=serializer.instance,
        )

    def perform_destroy(self: "FAQAdminDetailView", instance: FAQ) -> None:
        """Delete FAQ and log audit event."""
        _snapshot_before = build_audit_snapshot(instance)
        logger.info(
            "FAQ deleted",
            extra={
                "event": "cms.faq.deleted",
                "faq_id": str(instance.id),
            },
        )
        audit_log(
            actor=self.request.user,
            action="deleted",
            module=AuditModuleChoices.FAQ,
            request=self.request,
            data_before=_snapshot_before,
            content_object=instance,
        )
        instance.delete()
