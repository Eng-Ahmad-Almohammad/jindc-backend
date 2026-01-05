"""Views for content app API endpoints."""

from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import serializers, status, viewsets
from rest_framework.generics import ListCreateAPIView
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from superset_integration.models import Dashboard, Dataset

from .filters import GovernorateFilter
from .models import ContentNode, Governorate, SectionMetadata, TopicMetadata
from .serializers import (
    ContentNodeCreateSerializer,
    ContentNodeDetailSerializer,
    ContentNodeListSerializer,
    ContentTreeRangeSerializer,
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
            # Note: Topics don't have parents, so no need to prefetch parent metadata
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
            .select_related("parent", "parent__topic_meta")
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
            .select_related("parent", "parent__section_meta")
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


def _parse_and_validate_level_range(
    request: Request,
) -> tuple[int, int]:
    """Parse and validate from/to level parameters from request.

    Args:
        request: The HTTP request object.

    Returns:
        Tuple of (from_level, to_level) as integers.

    Raises:
        ValidationError: If parameters are invalid.
    """
    from_param = request.query_params.get("from")
    to_param = request.query_params.get("to")

    try:
        if from_param:
            from_level = int(from_param)
            if from_level < 1 or from_level > 4:
                raise serializers.ValidationError(
                    {"detail": ["From level must be between 1 and 4."]},
                    code="invalid",
                )
        else:
            # If only `to` is provided, default `from` to 1
            from_level = 1

        if to_param:
            to_level = int(to_param)
            if to_level < 1 or to_level > 4:
                raise serializers.ValidationError(
                    {"detail": ["To level must be between 1 and 4."]},
                    code="invalid",
                )
        else:
            # If only `from` is provided, default `to` to 4 (leaf level)
            to_level = 4

        # Validate range
        if from_level > to_level:
            raise serializers.ValidationError(
                {"detail": ["From level must be less than or equal to to level."]},
                code="invalid",
            )

    except (ValueError, TypeError):
        raise serializers.ValidationError(
            {"detail": ["Level parameters must be valid integers between 1 and 4."]},
            code="invalid",
        )

    return from_level, to_level


class ContentTreeRangeView(APIView):
    """View for retrieving content tree with level range filtering (from/to)."""

    def _build_prefetch_related(self: "ContentTreeRangeView", to_level: int) -> list:
        """Build optimized prefetch_related list based on to_level."""
        prefetch_related = []
        if to_level >= 2:
            # Need sections (level 2)
            if to_level >= 3:
                # Need folders (level 3)
                if to_level >= 4:
                    # Need datasets (level 4)
                    prefetch_related.append("children__children__datasets")
                else:
                    # Only need folders, not datasets
                    prefetch_related.append("children__children")
                prefetch_related.append("children__section_meta")
            else:
                # Only need sections, not folders/datasets
                prefetch_related.append("children")
                prefetch_related.append("children__section_meta")
        return prefetch_related

    def _build_select_related(
        self: "ContentTreeRangeView",
        from_level: int,
        to_level: int,
    ) -> list:
        """Build optimized select_related list based on level range."""
        select_related = ["parent"]
        if from_level <= 1 and to_level >= 1:
            select_related.append("topic_meta")
        if from_level <= 2 and to_level >= 2:
            select_related.append("section_meta")
        return select_related

    def _collect_dashboard_node_ids(
        self: "ContentTreeRangeView",
        node: ContentNode,
        from_level: int,
        to_level: int,
    ) -> list[str]:
        """Collect node IDs that need dashboards based on level range."""
        node_ids = []

        # Add node itself if it's within level range
        is_topic_in_range = node.type == "topic" and 1 >= from_level and 1 <= to_level
        is_section_in_range = (
            node.type == "section" and 2 >= from_level and 2 <= to_level
        )
        is_folder_in_range = node.type == "folder" and 3 >= from_level and 3 <= to_level

        if is_topic_in_range or is_section_in_range or is_folder_in_range:
            node_ids.append(str(node.id))

        # Add children based on level range
        is_topic_with_sections = node.type == "topic" and to_level >= 2
        is_section_with_folders = node.type == "section" and to_level >= 3
        level_2_in_range = 2 >= from_level and 2 <= to_level
        level_3_in_range = 3 >= from_level and 3 <= to_level

        if is_topic_with_sections and level_2_in_range:
            # Add section IDs if level 2 is in range
            node_ids.extend(
                str(section.id) for section in node.children.filter(type="section")
            )
            # Add folder IDs if level 3 is also in range
            if to_level >= 3 and level_3_in_range:
                for section in node.children.filter(type="section"):
                    node_ids.extend(
                        str(folder.id)
                        for folder in section.children.filter(type="folder")
                    )
        elif is_section_with_folders and level_3_in_range:
            # Add folder IDs if level 3 is in range
            node_ids.extend(
                str(folder.id) for folder in node.children.filter(type="folder")
            )

        return node_ids

    def _attach_prefetched_dashboards(
        self: "ContentTreeRangeView",
        node: ContentNode,
        dashboards_by_node: dict,
        node_ids: list[str],
        to_level: int,
    ) -> None:
        """Attach prefetched dashboards to node and its children."""
        # Attach to the main node if it's in range
        if str(node.id) in node_ids:
            node._prefetched_dashboards = dashboards_by_node.get(str(node.id), [])

        # Attach to children sections (only if level 2 is in range)
        if node.type == "topic" and to_level >= 2:
            self._attach_section_dashboards(
                node,
                dashboards_by_node,
                node_ids,
                to_level,
            )
        elif node.type == "section" and to_level >= 3:
            self._attach_folder_dashboards(node, dashboards_by_node, node_ids)

    def _attach_section_dashboards(
        self: "ContentTreeRangeView",
        node: ContentNode,
        dashboards_by_node: dict,
        node_ids: list[str],
        to_level: int,
    ) -> None:
        """Attach dashboards to sections and their folders."""
        for section in node.children.filter(type="section"):
            if str(section.id) in node_ids:
                section._prefetched_dashboards = dashboards_by_node.get(
                    str(section.id),
                    [],
                )
            # Attach to grandchildren folders (only if level 3 is in range)
            if to_level >= 3:
                for folder in section.children.filter(type="folder"):
                    if str(folder.id) in node_ids:
                        folder._prefetched_dashboards = dashboards_by_node.get(
                            str(folder.id),
                            [],
                        )

    def _attach_folder_dashboards(
        self: "ContentTreeRangeView",
        node: ContentNode,
        dashboards_by_node: dict,
        node_ids: list[str],
    ) -> None:
        """Attach dashboards to folders."""
        for folder in node.children.filter(type="folder"):
            if str(folder.id) in node_ids:
                folder._prefetched_dashboards = dashboards_by_node.get(
                    str(folder.id),
                    [],
                )

    def _build_topics_queryset(
        self: "ContentTreeRangeView",
        to_level: int,
        prefetch_related: list,
    ) -> QuerySet[ContentNode]:
        """Build queryset for topics (level 1)."""
        queryset = ContentNode.objects.filter(type="topic")
        if to_level >= 1:
            queryset = queryset.select_related("topic_meta")
        if prefetch_related:
            queryset = queryset.prefetch_related(*prefetch_related)
        return queryset

    def _build_sections_queryset(
        self: "ContentTreeRangeView",
        to_level: int,
    ) -> QuerySet[ContentNode]:
        """Build queryset for sections (level 2)."""
        queryset = ContentNode.objects.filter(type="section")
        if to_level >= 2:
            queryset = queryset.select_related("section_meta", "parent")
        # Adjust prefetch for sections (they need folders, not sections)
        section_prefetch = []
        if to_level >= 3:
            if to_level >= 4:
                section_prefetch.append("children__datasets")
            else:
                section_prefetch.append("children")
        if section_prefetch:
            queryset = queryset.prefetch_related(*section_prefetch)
        return queryset

    def _build_folders_queryset(
        self: "ContentTreeRangeView",
        to_level: int,
    ) -> QuerySet[ContentNode]:
        """Build queryset for folders (level 3)."""
        queryset = ContentNode.objects.filter(type="folder")
        queryset = queryset.select_related("parent", "parent__parent")
        if to_level >= 4:
            queryset = queryset.prefetch_related("datasets")
        return queryset

    def _build_full_tree_queryset(
        self: "ContentTreeRangeView",
        from_level: int,
        to_level: int,
        prefetch_related: list,
    ) -> QuerySet[ContentNode]:
        """Build queryset for full tree based on from_level.

        Args:
            from_level: Starting level (1-4)
            to_level: Ending level (1-4)
            prefetch_related: List of prefetch_related paths

        Returns:
            QuerySet filtered to the appropriate level
        """
        if from_level == 1:
            queryset = self._build_topics_queryset(to_level, prefetch_related)
        elif from_level == 2:
            queryset = self._build_sections_queryset(to_level)
        elif from_level == 3:
            queryset = self._build_folders_queryset(to_level)
        else:
            # from_level == 4: Query folders with datasets
            queryset = self._build_folders_queryset(to_level)

        return queryset.order_by("created_at")

    def get(
        self: "ContentTreeRangeView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Get the content tree filtered by level range.

        Query Parameters:
            from (optional): Start level (1-4). Default: 1.
                            - 1: Topic
                            - 2: Section
                            - 3: Folder
                            - 4: Dataset
            to (optional): End level (1-4). Default: 4.
                          If only `from` is provided, `to` defaults to 4.
                          If only `to` is provided, `from` defaults to 1.
            node_id (optional): ID of a specific node to get sub-tree for.
                              If provided, returns sub-tree starting from that node.
                              If not provided, returns all topics.

        Returns:
            - If node_id provided: Sub-tree starting from that node (as single object)
            - If no node_id: Full tree (array of all topics)
            - Structure is filtered based on from/to level range.

        """
        # Parse and validate level range parameters
        from_level, to_level = _parse_and_validate_level_range(request)
        node_id = request.query_params.get("node_id")

        if node_id:
            return self._get_subtree_response(request, node_id, from_level, to_level)
        return self._get_full_tree_response(request, from_level, to_level)

    def _get_subtree_response(
        self: "ContentTreeRangeView",
        request: Request,
        node_id: str,
        from_level: int,
        to_level: int,
    ) -> Response:
        """Get sub-tree response for a specific node."""
        # Build optimized prefetch/select based on level range
        prefetch_related = self._build_prefetch_related(to_level)
        select_related = self._build_select_related(from_level, to_level)

        try:
            base_queryset = ContentNode.objects.select_related(*select_related)
            base_queryset = self._add_subtree_prefetches(
                base_queryset,
                to_level,
                prefetch_related,
            )
            node = base_queryset.get(id=node_id)
            self._prefetch_dashboards_for_node(node, from_level, to_level)
        except ContentNode.DoesNotExist:
            raise serializers.ValidationError(
                {"detail": f"Node with id '{node_id}' not found."},
                code="invalid",
            )

        serializer = ContentTreeRangeSerializer(
            node,
            context={
                "request": request,
                "from_level": from_level,
                "to_level": to_level,
            },
        )
        return Response(serializer.data)

    def _add_subtree_prefetches(
        self: "ContentTreeRangeView",
        base_queryset: QuerySet[ContentNode],
        to_level: int,
        prefetch_related: list,
    ) -> QuerySet[ContentNode]:
        """Add prefetch_related optimizations for sub-tree queries."""
        # For sections: prefetch folders (children) if to_level >= 3
        if to_level >= 3:
            base_queryset = base_queryset.prefetch_related("children")
        # For folders: prefetch datasets if to_level >= 4
        if to_level >= 4:
            base_queryset = base_queryset.prefetch_related(
                "datasets",
                "children__datasets",
            )
        # Add children prefetch based on to_level (for topics)
        if prefetch_related:
            base_queryset = base_queryset.prefetch_related(*prefetch_related)
        return base_queryset

    def _prefetch_dashboards_for_node(
        self: "ContentTreeRangeView",
        node: ContentNode,
        from_level: int,
        to_level: int,
    ) -> None:
        """Prefetch and attach dashboards for a node and its descendants."""
        contentnode_ct = ContentType.objects.get_for_model(ContentNode)
        node_ids = self._collect_dashboard_node_ids(node, from_level, to_level)

        if not node_ids:
            node._prefetched_dashboards = []
            return

        dashboards = Dashboard.objects.filter(
            content_type=contentnode_ct,
            object_id__in=node_ids,
            is_published=True,
        )

        # Group dashboards by node_id
        dashboards_by_node = {}
        for dashboard in dashboards:
            node_id_str = dashboard.object_id
            if node_id_str not in dashboards_by_node:
                dashboards_by_node[node_id_str] = []
            dashboards_by_node[node_id_str].append(dashboard)

        self._attach_prefetched_dashboards(node, dashboards_by_node, node_ids, to_level)

    def _get_full_tree_response(
        self: "ContentTreeRangeView",
        request: Request,
        from_level: int,
        to_level: int,
    ) -> Response:
        """Get full tree response (all topics or filtered by from_level)."""
        # Special case: when from_level=4, return datasets directly
        if from_level == 4:
            return self._get_datasets_response()

        # Build optimized prefetch based on level range
        prefetch_related = self._build_prefetch_related(to_level)
        queryset = self._build_full_tree_queryset(
            from_level,
            to_level,
            prefetch_related,
        )

        serializer = ContentTreeRangeSerializer(
            queryset,
            many=True,
            context={
                "request": request,
                "from_level": from_level,
                "to_level": to_level,
            },
        )
        return Response(serializer.data)

    def _get_datasets_response(self: "ContentTreeRangeView") -> Response:
        """Get response with datasets only (level 4)."""
        from superset_integration.models import Dataset

        datasets = Dataset.objects.select_related(
            "node",
            "node__parent",
            "node__parent__parent",
        ).all()

        # Return datasets as flat list with same structure as serializer
        return Response(
            [
                {
                    "id": dataset.id,
                    "name_en": dataset.name_en,
                    "name_ar": dataset.name_ar,
                    "description_en": None,  # Datasets don't have description
                    "description_ar": None,
                    "superset_dataset_id": dataset.superset_dataset_id,
                    "is_published": dataset.is_published,
                    "sections": [],  # Empty since we're at dataset level
                    "metadata": None,
                    "dashboards": [],
                    "kpis": [],
                }
                for dataset in datasets
            ],
        )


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


class GovernorateViewSet(viewsets.ModelViewSet):
    """ViewSet for managing governorates.

    Business Rules:
    - list and retrieve: Public (no authentication required)
    - update and partial_update: Require permission with EMPLOYEE context
    - create and delete: Not allowed
    """

    queryset = (
        Governorate.objects.all()
        .select_related("region")
        .prefetch_related("districts", "nearest_governorate")
        .order_by("code")
    )
    filter_backends = [DjangoFilterBackend]
    filterset_class = GovernorateFilter

    def get_serializer_class(
        self: "GovernorateViewSet",
    ) -> type[serializers.ModelSerializer]:
        """Return appropriate serializer based on action."""
        if self.action in ["update", "partial_update"]:
            from .serializers import GovernorateUpdateSerializer

            return GovernorateUpdateSerializer
        return GovernorateListSerializer

    def get_permissions(
        self: "GovernorateViewSet",
    ) -> list[Any]:
        """Return permission classes based on action."""
        from rest_framework.permissions import AllowAny

        from identity.permissions import HasPermissionWithContext

        if self.action in ["list", "retrieve"]:
            # Public access - no authentication required
            return [AllowAny()]
        elif self.action in ["update", "partial_update"]:
            # Require permission with EMPLOYEE context
            return [
                HasPermissionWithContext(
                    "content.governorate.update_governorate",
                    access_context="EMPLOYEE",
                ),
            ]
        # For create and delete, deny access (use default permissions which will deny)
        return super().get_permissions()

    def create(
        self: "GovernorateViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Create operation is not allowed."""
        return Response(
            {"detail": "Create operation is not allowed for governorates."},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def destroy(
        self: "GovernorateViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Delete operation is not allowed."""
        return Response(
            {"detail": "Delete operation is not allowed for governorates."},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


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
