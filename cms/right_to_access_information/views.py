"""Views for right_to_access_information app API endpoints."""

from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from cms.right_to_access_information.models import RightToAccessInformation
from cms.right_to_access_information.serializers import RightToAccessInformationSerializer
from identity.permissions import HasPermissionWithContext


class RightToAccessInformationListView(ListAPIView):
    """List view for RightToAccessInformation singleton model.

    Business Rules:
    - GET: Returns the single RightToAccessInformation record if it exists, or empty list if not
    Public access (no authentication required).
    """

    serializer_class = RightToAccessInformationSerializer
    permission_classes = [AllowAny]

    def get_queryset(
        self: "RightToAccessInformationListView",
    ) -> list[RightToAccessInformation]:
        """Return the single RightToAccessInformation instance as a list."""
        instance = RightToAccessInformation.objects.first()
        if instance:
            return [instance]
        return []


class RightToAccessInformationCreateUpdateView(APIView):
    """Create or update view for RightToAccessInformation singleton model (upsert).

    Business Rules:
    - POST: Creates or updates the RightToAccessInformation record (upsert)
    Requires EMPLOYEE context with write_righttoaccessinformation permission.
    """

    serializer_class = RightToAccessInformationSerializer

    def get_permissions(
        self: "RightToAccessInformationCreateUpdateView",
    ) -> list[object]:
        """Return permission instances."""
        return [
            HasPermissionWithContext(
                "cms.righttoaccessinformation.write_righttoaccessinformation",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "RightToAccessInformationCreateUpdateView",
        request: Request,
    ) -> Response:
        """Create or update the RightToAccessInformation record (upsert)."""
        instance = RightToAccessInformation.objects.first()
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
