"""Views for CMS service instructions endpoints."""

from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from cms.service_instructions.models import ServiceInstruction
from cms.service_instructions.serializers import ServiceInstructionAdminSerializer, ServiceInstructionSerializer
from identity.permissions import HasPermissionWithContext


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
