"""Views for config app API endpoints."""

from rest_framework import status, viewsets
from rest_framework.request import Request
from rest_framework.response import Response

from .models import PopulationGlobalVariables
from .serializers import PopulationGlobalVariablesSerializer


class PopulationGlobalVariablesViewSet(viewsets.ModelViewSet):
    """ViewSet for managing PopulationGlobalVariables (singleton pattern)."""

    queryset = PopulationGlobalVariables.objects.all()
    serializer_class = PopulationGlobalVariablesSerializer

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

    def destroy(
        self: "PopulationGlobalVariablesViewSet",
        request: Request,
        pk: str | None = None,
    ) -> Response:
        """Delete the single PopulationGlobalVariables record."""
        instance = PopulationGlobalVariables.objects.first()
        if not instance:
            return Response(
                {"detail": "PopulationGlobalVariables record not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)
