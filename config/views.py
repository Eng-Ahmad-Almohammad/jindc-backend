"""Views for config app API endpoints."""

from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from identity.permissions import HasPermissionWithContext

from .models import PopulationGlobalVariables
from .serializers import PopulationGlobalVariablesSerializer


class PopulationGlobalVariablesListView(ListAPIView):
    """List view for PopulationGlobalVariables singleton model.

    Business Rules:
    - GET: Returns the single record if it exists, or empty list if not.
    Public access (no authentication required).
    """

    serializer_class = PopulationGlobalVariablesSerializer
    permission_classes = [AllowAny]

    def get_queryset(
        self: "PopulationGlobalVariablesListView",
    ) -> list[PopulationGlobalVariables]:
        """Return the single PopulationGlobalVariables instance as a list."""
        instance = PopulationGlobalVariables.objects.first()
        if instance:
            return [instance]
        return []


class PopulationGlobalVariablesCreateUpdateView(APIView):
    """Create or update view for PopulationGlobalVariables singleton model (upsert).

    Business Rules:
    - POST: Creates or updates the record (upsert)
    Requires EMPLOYEE context with write_populationglobalvariables permission.
    """

    serializer_class = PopulationGlobalVariablesSerializer

    def get_permissions(
        self: "PopulationGlobalVariablesCreateUpdateView",
    ) -> list[object]:
        """Return permission instances."""
        return [
            HasPermissionWithContext(
                "config.populationglobalvariables.write_populationglobalvariables",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "PopulationGlobalVariablesCreateUpdateView",
        request: Request,
    ) -> Response:
        """Create or update the PopulationGlobalVariables record (upsert)."""
        instance = PopulationGlobalVariables.objects.first()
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
