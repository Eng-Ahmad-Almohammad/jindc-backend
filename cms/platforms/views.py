"""Views for CMS platforms endpoints."""

from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from cms.platforms.models import Platform
from cms.platforms.serializers import PlatformAdminSerializer, PlatformSerializer
from identity.permissions import HasPermissionWithContext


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
        return Response(data)

    def post(self: "PlatformAdminListCreateView", request: Request) -> Response:
        """Create a new platform (admin)."""
        serializer = self.serializer_class(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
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
