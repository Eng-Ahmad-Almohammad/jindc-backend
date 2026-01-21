"""Views for contact_us app API endpoints."""

from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from cms.contact_us.models import ContactUs
from cms.contact_us.serializers import ContactUsSerializer
from identity.permissions import HasPermissionWithContext


class ContactUsListView(ListAPIView):
    """List view for ContactUs singleton model.

    Business Rules:
    - GET: Returns the single ContactUs record if it exists, or empty list if not
    Public access (no authentication required).
    """

    serializer_class = ContactUsSerializer
    permission_classes = [AllowAny]

    def get_queryset(self: "ContactUsListView") -> list[ContactUs]:
        """Return the single ContactUs instance as a list."""
        instance = ContactUs.objects.first()
        if instance:
            return [instance]
        return []


class ContactUsCreateUpdateView(APIView):
    """Create or update view for ContactUs singleton model (upsert).

    Business Rules:
    - POST: Creates or updates the ContactUs record (upsert)
    Requires EMPLOYEE context with write_contactus permission.
    """

    serializer_class = ContactUsSerializer

    def get_permissions(self: "ContactUsCreateUpdateView") -> list[object]:
        """Return permission instances."""
        return [
            HasPermissionWithContext(
                "cms.contactus.write_contactus",
                access_context="EMPLOYEE",
            ),
        ]

    def post(self: "ContactUsCreateUpdateView", request: Request) -> Response:
        """Create or update the ContactUs record (upsert)."""
        instance = ContactUs.objects.first()
        serializer = self.serializer_class(
            instance,
            data=request.data,
            partial=bool(instance),
            context={"request": request},
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        if instance:
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.data, status=status.HTTP_201_CREATED)
