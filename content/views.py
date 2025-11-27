"""Views for content app API endpoints."""

from typing import Any, List

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import ListCreateAPIView
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from superset_integration.models import Dataset

from .filters import GovernorateFilter
from .models import CalendarEvent, ContentNode, Governorate, SectionMetadata, TopicMetadata
from .serializers import (
    CalendarEventSerializer,
    ContentNodeCreateSerializer,
    ContentNodeDetailSerializer,
    ContentNodeListSerializer,
    ContentTreeSerializer,
    GovernorateListSerializer,
    SectionMetadataSerializer,
    TopicMetadataSerializer,
)


class TopicViewSet(viewsets.ModelViewSet):
    """ViewSet for managing topics."""

    queryset = ContentNode.objects.filter(type="topic").select_related(
        "parent",
        "topic_meta",
    )

    def get_queryset(self: "TopicViewSet") -> QuerySet[ContentNode]:
        """Get queryset with appropriate prefetching based on action."""
        queryset = super().get_queryset().order_by("created_at")
        if self.action == "retrieve":
            # Prefetch children hierarchy for detail view
            queryset = queryset.prefetch_related(
                "children__children__datasets",
                "children__section_meta",
            )
        return queryset

    def get_serializer_class(self: "TopicViewSet") -> serializers.ModelSerializer:
        """Return appropriate serializer based on action."""
        if self.action == "list":
            return ContentNodeListSerializer
        elif self.action in ["create", "update", "partial_update"]:
            return ContentNodeCreateSerializer
        return ContentNodeDetailSerializer

    def get_serializer_context(self: "TopicViewSet") -> dict:
        """Add node type to serializer context."""
        context = super().get_serializer_context()
        context["node_type"] = "topic"
        return context

    def perform_create(
        self: "TopicViewSet",
        serializer: ContentNodeCreateSerializer,
    ) -> None:
        """Create a topic (no parent)."""
        serializer.save(type="topic", parent=None)


class SectionViewSet(viewsets.ModelViewSet):
    """ViewSet for managing sections under topics."""

    serializer_class = ContentNodeListSerializer

    def get_queryset(self: "SectionViewSet") -> QuerySet[ContentNode]:
        """Get sections for a specific topic."""
        topic_id = self.kwargs.get("topic_pk")
        queryset = (
            ContentNode.objects.filter(
                type="section",
                parent_id=topic_id,
            )
            .select_related("parent")
            .order_by("created_at")
        )
        if self.action == "retrieve":
            # Prefetch children hierarchy for detail view
            queryset = queryset.prefetch_related(
                "children__datasets",
            )
        return queryset

    def get_serializer_class(self: "SectionViewSet") -> serializers.ModelSerializer:
        """Return appropriate serializer based on action."""
        if self.action == "list":
            return ContentNodeListSerializer
        elif self.action in ["create", "update", "partial_update"]:
            return ContentNodeCreateSerializer
        return ContentNodeDetailSerializer

    def get_serializer_context(self: "SectionViewSet") -> dict:
        """Add node type to serializer context."""
        context = super().get_serializer_context()
        context["node_type"] = "section"
        return context

    def perform_create(
        self: "SectionViewSet",
        serializer: ContentNodeCreateSerializer,
    ) -> None:
        """Create a section under a topic."""
        topic_id = self.kwargs.get("topic_pk")
        topic = get_object_or_404(ContentNode, id=topic_id, type="topic")
        serializer.save(type="section", parent=topic)


class FolderViewSet(viewsets.ModelViewSet):
    """ViewSet for managing folders under sections."""

    serializer_class = ContentNodeListSerializer

    def get_queryset(self: "FolderViewSet") -> QuerySet[ContentNode]:
        """Get folders for a specific section."""
        section_id = self.kwargs.get("section_pk")
        queryset = (
            ContentNode.objects.filter(
                type="folder",
                parent_id=section_id,
            )
            .select_related("parent")
            .order_by("created_at")
        )
        if self.action == "retrieve":
            # Prefetch datasets for detail view
            queryset = queryset.prefetch_related("datasets")
        return queryset

    def get_serializer_class(self: "FolderViewSet") -> serializers.ModelSerializer:
        """Return appropriate serializer based on action."""
        if self.action == "list":
            return ContentNodeListSerializer
        elif self.action in ["create", "update", "partial_update"]:
            return ContentNodeCreateSerializer
        return ContentNodeDetailSerializer

    def get_serializer_context(self: "FolderViewSet") -> dict:
        """Add node type to serializer context."""
        context = super().get_serializer_context()
        context["node_type"] = "folder"
        return context

    def perform_create(
        self: "FolderViewSet",
        serializer: ContentNodeCreateSerializer,
    ) -> None:
        """Create a folder under a section."""
        section_id = self.kwargs.get("section_pk")
        section = get_object_or_404(ContentNode, id=section_id, type="section")
        serializer.save(type="folder", parent=section)


class ContentTreeView(ListCreateAPIView):
    """View for retrieving the full content hierarchy or sub-tree for a specific node."""

    serializer_class = ContentTreeSerializer

    def get_queryset(self: "ContentTreeView") -> QuerySet[ContentNode]:
        """Get content tree queryset based on optional node_id parameter."""
        node_id = self.request.query_params.get("node_id")

        if node_id:
            # Return sub-tree starting from the specified node
            return (
                ContentNode.objects.filter(id=node_id)
                .prefetch_related(
                    "children__children__datasets",
                    "topic_meta",
                    "children__section_meta",
                )
                .order_by("created_at")
            )
        else:
            # Return full tree (all topics) with metadata for topics and their sections
            return (
                ContentNode.objects.filter(type="topic")
                .prefetch_related(
                    "children__children__datasets",
                    "topic_meta",
                    "children__section_meta",
                )
                .order_by("created_at")
            )

    def get(
        self: "ContentTreeView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Get the nested content tree.

        Query Parameters:
            node_id (optional): ID of the node to get sub-tree for.
                               If not provided, returns full tree (all topics).

        Returns:
            - If node_id provided: Sub-tree starting from that node (as single object)
            - If no node_id: Full tree (array of all topics)
        """
        queryset = self.get_queryset()

        if not queryset.exists():
            node_id = request.query_params.get("node_id")
            if node_id:
                return Response(
                    {"detail": f"Node with id '{node_id}' not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            return Response([])

        # If node_id is provided, return single object; otherwise return array
        node_id = request.query_params.get("node_id")
        if node_id:
            serializer = self.get_serializer(queryset.first())
            return Response(serializer.data)
        else:
            serializer = self.get_serializer(queryset, many=True)
            return Response(serializer.data)


class TopicMetadataViewSet(viewsets.ModelViewSet):
    """ViewSet for managing topic metadata."""

    serializer_class = TopicMetadataSerializer

    def get_queryset(self: "TopicMetadataViewSet") -> QuerySet[TopicMetadata]:
        """Get metadata for a specific topic."""
        topic_id = self.kwargs.get("topic_pk")
        return TopicMetadata.objects.filter(node_id=topic_id)

    def get_serializer_context(self: "TopicMetadataViewSet") -> dict:
        """Add node to serializer context."""
        context = super().get_serializer_context()
        topic_id = self.kwargs.get("topic_pk")
        if topic_id:
            topic = get_object_or_404(ContentNode, id=topic_id, type="topic")
            context["node"] = topic
        return context

    def perform_create(
        self: "TopicMetadataViewSet",
        serializer: TopicMetadataSerializer,
    ) -> None:
        """Create metadata for a topic."""
        topic_id = self.kwargs.get("topic_pk")
        topic = get_object_or_404(ContentNode, id=topic_id, type="topic")
        serializer.save(node=topic)

    def destroy(
        self: "TopicMetadataViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Prevent deletion of topic metadata.

        Metadata should be updated, not deleted. To remove data, update fields to null/empty.
        """
        return Response(
            {
                "detail": "Deletion of metadata is not allowed. Update fields to null/empty instead.",
            },
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class SectionMetadataViewSet(viewsets.ModelViewSet):
    """ViewSet for managing section metadata."""

    serializer_class = SectionMetadataSerializer

    def get_queryset(self: "SectionMetadataViewSet") -> QuerySet[SectionMetadata]:
        """Get metadata for a specific section."""
        section_id = self.kwargs.get("section_pk")
        return SectionMetadata.objects.filter(node_id=section_id)

    def get_serializer_context(self: "SectionMetadataViewSet") -> dict:
        """Add node to serializer context."""
        context = super().get_serializer_context()
        section_id = self.kwargs.get("section_pk")
        if section_id:
            section = get_object_or_404(ContentNode, id=section_id, type="section")
            context["node"] = section
        return context

    def perform_create(
        self: "SectionMetadataViewSet",
        serializer: SectionMetadataSerializer,
    ) -> None:
        """Create metadata for a section."""
        section_id = self.kwargs.get("section_pk")
        section = get_object_or_404(ContentNode, id=section_id, type="section")
        serializer.save(node=section)

    def destroy(
        self: "SectionMetadataViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Prevent deletion of section metadata.

        Metadata should be updated, not deleted. To remove data, update fields to null/empty.
        """
        return Response(
            {
                "detail": "Deletion of metadata is not allowed. Update fields to null/empty instead.",
            },
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class CalendarEventViewSet(viewsets.ModelViewSet):
    """ViewSet for managing calendar events."""

    queryset = CalendarEvent.objects.all().select_related("node").order_by("-date")
    serializer_class = CalendarEventSerializer

    @action(detail=False, methods=["get"], url_path="by-node/(?P<node_id>[^/.]+)")
    def by_node(
        self: "CalendarEventViewSet",
        request: Request,
        node_id: str | None = None,
        *args: Any,
        **kwargs: Any,
    ) -> Response[List[CalendarEventSerializer]]:
        """Get events linked to a specific node."""
        events = self.queryset.filter(node_id=node_id)
        serializer = self.get_serializer(events, many=True)
        return Response(serializer.data)


class GovernorateViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for retrieving governorates with all related data (GET only)."""

    queryset = (
        Governorate.objects.all()
        .select_related("region")
        .prefetch_related("districts", "nearest_governorate")
        .order_by("code")
    )
    serializer_class = GovernorateListSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = GovernorateFilter


class StatisticsView(APIView):
    """View for retrieving content statistics."""

    def get(self: "StatisticsView", request: Request) -> Response:
        """Get statistics about content.

        Returns:
            - topics_count: Count of content nodes with type="topic"
            - published_datasets_count: Count of datasets where is_published=True
            - last_topic_year: Year from the last topic's updated_at date
            - governorates_count: Count of governorates
        """
        # 1. Count of topics
        topics_count = ContentNode.objects.filter(type="topic").count()

        # 2. Count of published datasets
        published_datasets_count = Dataset.objects.filter(is_published=True).count()

        # 3. Year from the last topic's updated_at date
        last_topic = (
            ContentNode.objects.filter(type="topic").order_by("-updated_at").first()
        )
        last_topic_year = None
        if last_topic:
            last_topic_year = last_topic.updated_at.year

        # 4. Count of governorates
        governorates_count = Governorate.objects.count()

        return Response(
            {
                "topics_count": topics_count,
                "published_datasets_count": published_datasets_count,
                "last_topic_year": last_topic_year,
                "governorates_count": governorates_count,
            },
        )
