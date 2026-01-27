"""Views for CMS FAQ endpoints."""

from rest_framework.generics import ListAPIView, ListCreateAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import AllowAny, BasePermission

from cms.faq.models import FAQ
from cms.faq.serializers import FAQAdminSerializer, FAQSerializer
from identity.permissions import HasPermissionWithContext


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
