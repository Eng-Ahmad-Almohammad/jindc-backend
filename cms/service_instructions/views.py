"""Views for CMS service instructions endpoints."""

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
from cms.service_instructions.models import ServiceInstruction
from cms.service_instructions.serializers import ServiceInstructionAdminSerializer, ServiceInstructionSerializer
from identity.permissions import HasPermissionWithContext

logger = logging.getLogger(__name__)


class ServiceInstructionListView(ListAPIView):
    """Public list view for service instructions.

    - GET /service-instructions/ -> list all service instructions
    """

    serializer_class = ServiceInstructionSerializer
    permission_classes = [AllowAny]
    queryset = ServiceInstruction.objects.all().order_by("-created_at")


class ServiceInstructionAdminListCreateView(APIView):
    """Admin list + create for service instructions (for frontend admin UI)."""

    serializer_class = ServiceInstructionAdminSerializer

    def get_permissions(
        self: "ServiceInstructionAdminListCreateView",
    ) -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "POST":
            return [
                HasPermissionWithContext(
                    "cms.serviceinstruction.write_serviceinstruction",
                    access_context="EMPLOYEE",
                ),
            ]
        # GET doesn't require permission since public endpoints are open
        return []

    def get(
        self: "ServiceInstructionAdminListCreateView",
        request: Request,
    ) -> Response:
        """List all service instructions (admin)."""
        qs = ServiceInstruction.objects.all().order_by("-created_at")
        data = self.serializer_class(qs, many=True).data
        logger.info(
            "Service instruction list retrieved",
            extra={
                "event": "cms.service_instruction.list.retrieved",
                "result_count": len(data),
            },
        )
        return Response(data)

    def post(
        self: "ServiceInstructionAdminListCreateView",
        request: Request,
    ) -> Response:
        """Create a new service instruction (admin)."""
        serializer = self.serializer_class(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
        logger.info(
            "Service instruction created",
            extra={
                "event": "cms.service_instruction.created",
                "service_instruction_id": str(obj.id),
            },
        )

        audit_log(
            actor=request.user,
            action="created",
            module=AuditModuleChoices.SERVICE_INSTRUCTION,
            request=request,
            data_after=build_audit_snapshot(obj),
            content_object=obj,
        )

        return Response(self.serializer_class(obj).data, status=status.HTTP_201_CREATED)


class ServiceInstructionAdminDetailView(RetrieveUpdateDestroyAPIView):
    """Admin retrieve/update/delete for a service instruction (for frontend admin UI)."""

    serializer_class = ServiceInstructionAdminSerializer
    queryset = ServiceInstruction.objects.all()

    def get_permissions(
        self: "ServiceInstructionAdminDetailView",
    ) -> list[BasePermission]:
        """Return permission instances based on HTTP method."""
        if self.request.method == "GET":
            # GET doesn't require permission since public endpoints are open
            return []
        return [
            HasPermissionWithContext(
                "cms.serviceinstruction.write_serviceinstruction",
                access_context="EMPLOYEE",
            ),
        ]

    def perform_update(
        self: "ServiceInstructionAdminDetailView",
        serializer: ServiceInstructionAdminSerializer,
    ) -> None:
        """Update service instruction and log audit event."""
        _snapshot_before = build_audit_snapshot(serializer.instance)
        serializer.save()
        _db, _da = diff_snapshots(
            _snapshot_before,
            build_audit_snapshot(serializer.instance),
        )
        logger.info(
            "Service instruction updated",
            extra={
                "event": "cms.service_instruction.updated",
                "service_instruction_id": str(serializer.instance.id),
                "changed_fields_count": len(_da),
            },
        )
        audit_log(
            actor=self.request.user,
            action="updated",
            module=AuditModuleChoices.SERVICE_INSTRUCTION,
            request=self.request,
            data_before=_db,
            data_after=_da,
            content_object=serializer.instance,
        )

    def perform_destroy(
        self: "ServiceInstructionAdminDetailView",
        instance: ServiceInstruction,
    ) -> None:
        """Delete service instruction and log audit event."""
        _snapshot_before = build_audit_snapshot(instance)
        logger.info(
            "Service instruction deleted",
            extra={
                "event": "cms.service_instruction.deleted",
                "service_instruction_id": str(instance.id),
            },
        )
        audit_log(
            actor=self.request.user,
            action="deleted",
            module=AuditModuleChoices.SERVICE_INSTRUCTION,
            request=self.request,
            data_before=_snapshot_before,
            content_object=instance,
        )
        instance.delete()
