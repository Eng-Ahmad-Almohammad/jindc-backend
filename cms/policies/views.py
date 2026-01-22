"""Views for CMS policies endpoints."""

from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from cms.policies.models import PolicyPage
from cms.policies.serializers import PolicyPageAdminSerializer, PolicyPageListSerializer, PolicyPageSerializer
from identity.permissions import HasPermissionWithContext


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
        data = PolicyPageListSerializer(qs, many=True).data
        return Response(data)

    def post(self: "PolicyPageAdminListCreateView", request: Request) -> Response:
        """Create a new policy (admin)."""
        serializer = self.serializer_class(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        obj = serializer.save()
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
