"""Views for CMS social media endpoints."""

from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from cms.social_media.models import SocialMedia
from cms.social_media.serializers import SocialMediaAdminSerializer, SocialMediaSerializer
from identity.permissions import HasPermissionWithContext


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
        return Response(data)

    def post(self: "SocialMediaAdminListCreateView", request: Request) -> Response:
        """Create a new social media (admin)."""
        serializer = self.serializer_class(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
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
