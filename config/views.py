"""Views for config app API endpoints."""

from typing import TYPE_CHECKING

from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.request import Request
from rest_framework.response import Response

from identity.permissions import HasPermissionWithContext

if TYPE_CHECKING:
    from collections.abc import Sequence

from .models import PopulationGlobalVariables
from .serializers import PopulationGlobalVariablesSerializer


class PopulationGlobalVariablesViewSet(viewsets.ModelViewSet):
    """ViewSet for managing PopulationGlobalVariables (singleton pattern).

    Business Rules:
    - list and retrieve: Public (no authentication required)
    - create and update: Require permission with EMPLOYEE context
    - delete: Not allowed
    """

    queryset = PopulationGlobalVariables.objects.all()
    serializer_class = PopulationGlobalVariablesSerializer

    def get_permissions(
        self: "PopulationGlobalVariablesViewSet",
    ) -> "Sequence[BasePermission]":
        """Return permission classes based on action."""
        if self.action in ["list", "retrieve"]:
            # Public access - no authentication required
            return [AllowAny()]
        elif self.action in ["create", "update", "partial_update"]:
            # Require permission with EMPLOYEE context
            permission_code = (
                "config.populationglobalvariables.create_populationglobalvariables"
                if self.action == "create"
                else "config.populationglobalvariables.update_populationglobalvariables"
            )
            return [
                HasPermissionWithContext(
                    permission_code,
                    access_context="EMPLOYEE",
                ),
            ]
        # For any other action (including destroy), deny access
        return super().get_permissions()

    def list(self: "PopulationGlobalVariablesViewSet", request: Request) -> Response:
        """List the single PopulationGlobalVariables record.

        Returns the record if it exists, or empty list if not.
        """
        instance = PopulationGlobalVariables.objects.first()
        if instance:
            serializer = self.get_serializer(instance)
            return Response([serializer.data])
        return Response([])

    def retrieve(
        self: "PopulationGlobalVariablesViewSet",
        request: Request,
        pk: str | None = None,
    ) -> Response:
        """Retrieve the single PopulationGlobalVariables record."""
        instance = PopulationGlobalVariables.objects.first()
        if not instance:
            return Response(
                {"detail": "PopulationGlobalVariables record not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    def create(
        self: "PopulationGlobalVariablesViewSet",
        request: Request,
    ) -> Response:
        """Create the PopulationGlobalVariables record.

        Only one record is allowed. If a record already exists,
        validation will prevent creation.
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
            headers=headers,
        )

    def update(
        self: "PopulationGlobalVariablesViewSet",
        request: Request,
        pk: str | None = None,
    ) -> Response:
        """Update the single PopulationGlobalVariables record."""
        instance = PopulationGlobalVariables.objects.first()
        if not instance:
            return Response(
                {"detail": "PopulationGlobalVariables record not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = self.get_serializer(instance, data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    def partial_update(
        self: "PopulationGlobalVariablesViewSet",
        request: Request,
        pk: str | None = None,
    ) -> Response:
        """Partially update the single PopulationGlobalVariables record."""
        instance = PopulationGlobalVariables.objects.first()
        if not instance:
            return Response(
                {"detail": "PopulationGlobalVariables record not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)
