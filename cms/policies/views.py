"""Views for CMS policies endpoints."""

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
from cms.policies.models import PolicyPage
from cms.policies.serializers import PolicyPageAdminSerializer, PolicyPageListSerializer, PolicyPageSerializer
from identity.permissions import HasPermissionWithContext

logger = logging.getLogger(__name__)


class PolicyPageListView(ListAPIView):
    """Public list view for policy pages.

    - GET /policies/ -> list all policies (without descriptions)
    - GET /policies/<slug>/ -> list single policy (as [item] or []) (with descriptions)
    """

    permission_classes = [AllowAny]

    def get_serializer_class(
        self: "PolicyPageListView",
    ) -> type[PolicyPageListSerializer | PolicyPageSerializer]:
        """Return appropriate serializer based on whether slug is provided."""
        if self.kwargs.get("slug"):
            # Detail view: include descriptions
            return PolicyPageSerializer
        # List view: exclude descriptions to reduce payload
        return PolicyPageListSerializer

    def get_queryset(self: "PolicyPageListView") -> list[PolicyPage]:
        """Get the queryset for the policy page list view."""
        slug = self.kwargs.get("slug")
        if slug:
            instance = PolicyPage.objects.filter(slug=slug).first()
            return [instance] if instance else []
        return list(PolicyPage.objects.all().order_by("-created_at"))


class PolicyPageAdminListCreateView(APIView):
    """Admin list + create for policy pages (for frontend admin UI)."""

    serializer_class = PolicyPageAdminSerializer

    def get_permissions(self: "PolicyPageAdminListCreateView") -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "POST":
            return [
                HasPermissionWithContext(
                    "cms.policypage.write_policypage",
                    access_context="EMPLOYEE",
                ),
            ]
        # GET doesn't require permission since public endpoints are open
        return []

    def get(self: "PolicyPageAdminListCreateView", request: Request) -> Response:
        """List all policies (admin)."""
        qs = PolicyPage.objects.all().order_by("-created_at")
        data = PolicyPageSerializer(qs, many=True).data
        logger.info(
            "Policy page list retrieved",
            extra={
                "event": "cms.policy.list.retrieved",
                "result_count": len(data),
            },
        )
        return Response(data)

    def post(self: "PolicyPageAdminListCreateView", request: Request) -> Response:
        """Create a new policy (admin)."""
        serializer = self.serializer_class(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        logger.info(
            "Policy page created",
            extra={
                "event": "cms.policy.created",
                "policy_id": str(obj.id),
                "slug": obj.slug,
            },
        )

        audit_log(
            actor=request.user,
            action="created",
            module=AuditModuleChoices.POLICIES,
            request=request,
            data_after=build_audit_snapshot(obj),
            content_object=obj,
        )

        return Response(self.serializer_class(obj).data, status=status.HTTP_201_CREATED)


class PolicyPageAdminDetailView(RetrieveUpdateDestroyAPIView):
    """Admin retrieve/update/delete for a policy page (for frontend admin UI)."""

    serializer_class = PolicyPageAdminSerializer
    queryset = PolicyPage.objects.all()

    def get_permissions(self: "PolicyPageAdminDetailView") -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "GET":
            # GET doesn't require permission since public endpoints are open
            return []
        return [
            HasPermissionWithContext(
                "cms.policypage.write_policypage",
                access_context="EMPLOYEE",
            ),
        ]

    def perform_update(
        self: "PolicyPageAdminDetailView",
        serializer: PolicyPageAdminSerializer,
    ) -> None:
        """Update policy page and log audit event."""
        _snapshot_before = build_audit_snapshot(serializer.instance)
        serializer.save()
        _db, _da = diff_snapshots(
            _snapshot_before,
            build_audit_snapshot(serializer.instance),
        )
        logger.info(
            "Policy page updated",
            extra={
                "event": "cms.policy.updated",
                "policy_id": str(serializer.instance.id),
                "slug": serializer.instance.slug,
                "changed_fields_count": len(_da),
            },
        )
        audit_log(
            actor=self.request.user,
            action="updated",
            module=AuditModuleChoices.POLICIES,
            request=self.request,
            data_before=_db,
            data_after=_da,
            content_object=serializer.instance,
        )

    def perform_destroy(
        self: "PolicyPageAdminDetailView",
        instance: PolicyPage,
    ) -> None:
        """Delete policy page and log audit event."""
        _snapshot_before = build_audit_snapshot(instance)
        logger.info(
            "Policy page deleted",
            extra={
                "event": "cms.policy.deleted",
                "policy_id": str(instance.id),
                "slug": instance.slug,
            },
        )
        audit_log(
            actor=self.request.user,
            action="deleted",
            module=AuditModuleChoices.POLICIES,
            request=self.request,
            data_before=_snapshot_before,
            content_object=instance,
        )
        instance.delete()
