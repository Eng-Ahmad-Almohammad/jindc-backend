"""Views for the applications app."""

from typing import Any

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.generics import ListCreateAPIView, RetrieveAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.response import Response

from applications.filters import ServiceApplicationFilter
from applications.models import ResearcherApplication
from applications.serializers import (
    ResearcherApplicationCreateSerializer,
    ResearcherApplicationDetailSerializer,
    ServiceApplicationListSerializer,
)
from identity.permissions import HasAccessContext
from workflow.services import submit_content_to_workflow


class ServiceApplicationListCreateView(ListCreateAPIView):
    """List and create service applications for the current citizen user.

    GET: List all applications for the current user with filter and pagination support.
    POST: Create a new researcher application and submit it to workflow.
    """

    serializer_class = ServiceApplicationListSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = ServiceApplicationFilter
    pagination_class = LimitOffsetPagination

    def get_permissions(self: "ServiceApplicationDetailView") -> list[BasePermission]:
        """Require authentication and CITIZEN access context only."""
        return [
            HasAccessContext(required_context="CITIZEN"),
        ]

    def get_queryset(self: "ServiceApplicationListCreateView") -> Any:
        """Return applications owned by the current user only."""
        return ResearcherApplication.objects.filter(
            user=self.request.user,
        ).order_by("-created_at")

    def get_serializer_class(self: "ServiceApplicationListCreateView") -> type:
        """Return appropriate serializer based on request method."""
        if self.request.method == "POST":
            return ResearcherApplicationCreateSerializer
        return ServiceApplicationListSerializer

    def get_serializer_context(self: "ServiceApplicationListCreateView") -> dict:
        """Add request to serializer context."""
        context = super().get_serializer_context()
        context["request"] = self.request
        return context

    def create(
        self: "ServiceApplicationListCreateView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Create a new researcher application and submit to workflow."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = serializer.save()

        # Submit to workflow
        submit_content_to_workflow(application, request.user)

        # Return the created application detail
        detail_serializer = ResearcherApplicationDetailSerializer(application)
        return Response(detail_serializer.data, status=status.HTTP_201_CREATED)


class ServiceApplicationDetailView(RetrieveAPIView):
    """Retrieve a specific service application for the current citizen user."""

    serializer_class = ResearcherApplicationDetailSerializer

    def get_permissions(self: "ServiceApplicationDetailView") -> list[BasePermission]:
        """Require authentication and CITIZEN access context only."""
        return [
            HasAccessContext(required_context="CITIZEN"),
        ]

    def get_queryset(self: "ServiceApplicationDetailView") -> Any:
        """Return applications owned by the current user only."""
        return ResearcherApplication.objects.filter(user=self.request.user)
