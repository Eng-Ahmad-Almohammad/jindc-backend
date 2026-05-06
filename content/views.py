"""Views for content app API endpoints."""

import logging
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.db.models import Prefetch, QuerySet
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext_lazy as _
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import serializers, status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListCreateAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.diff import build_audit_snapshot, diff_snapshots
from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from identity.models import IdentityProviderAccount
from identity.permissions import HasPermissionWithContext
from superset_integration.models import Dashboard, Dataset
from workflow.models import WorkflowExecutionStatusChoices
from workflow.services import (
    _cleanup_content_node_references_on_delete,
    create_content_node_version_for_update,
    submit_content_to_workflow,
)
from workflow.utils import (
    check_active_workflow_in_children,
    check_active_workflow_in_version_chain,
    check_active_workflow_on_related_content_under_node,
    get_latest_published_versions,
    get_workflow_instance_for_content,
    has_newer_unarchived_version_in_chain,
)

from .filters import ContentNodeAdminFilter, GovernorateFilter, SectionListFilter, TableMetadataFilter
from .models import ContentNode, Governorate, SectionMetadata, SectionRole, TableMetadata, TopicFollow, TopicMetadata
from .serializers import (
    ContentNodeCreateSerializer,
    ContentNodeDetailSerializer,
    ContentNodeListSerializer,
    ContentTreeRangeSerializer,
    ContentTreeSerializer,
    GovernorateListSerializer,
    SectionMetadataSerializer,
    TableMetadataSerializer,
    TopicFollowCreateSerializer,
    TopicFollowListSerializer,
    TopicMetadataSerializer,
)

logger = logging.getLogger(__name__)

_NODE_TYPE_TO_AUDIT_MODULE = {
    "topic": AuditModuleChoices.TOPIC,
    "section": AuditModuleChoices.SECTION,
    "folder": AuditModuleChoices.FOLDER,
}


class TopicViewSet(viewsets.ModelViewSet):
    """ViewSet for managing topics."""

    queryset = ContentNode.objects.filter(type="topic").select_related(
        "parent",
        "topic_meta",
    )
    permission_classes = [AllowAny]

    def get_queryset(self: "TopicViewSet") -> QuerySet[ContentNode]:
        """Get queryset with appropriate prefetching based on action."""
        queryset = super().get_queryset().order_by("created_at")
        # Filter for only published content
        queryset = get_latest_published_versions(ContentNode, queryset)
        if self.action == "retrieve":
            latest_published_folders = get_latest_published_versions(
                ContentNode,
                ContentNode.objects.filter(type="folder", is_archived=False),
            ).prefetch_related("datasets")
            latest_published_sections = (
                get_latest_published_versions(
                    ContentNode,
                    ContentNode.objects.filter(type="section", is_archived=False),
                )
                .select_related("section_meta")
                .prefetch_related(
                    Prefetch("children", queryset=latest_published_folders),
                )
            )
            # Prefetch children hierarchy for detail view
            # Note: Topics don't have parents, so no need to prefetch parent metadata
            queryset = queryset.prefetch_related(
                Prefetch("children", queryset=latest_published_sections),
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

    def create(
        self: "TopicViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Create operation is not allowed for public endpoints."""
        return Response(
            {"detail": _("Create operation is not allowed for topics.")},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def update(
        self: "TopicViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Update operation is not allowed for public endpoints."""
        return Response(
            {"detail": _("Update operation is not allowed for topics.")},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def partial_update(
        self: "TopicViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Partial update operation is not allowed for public endpoints."""
        return Response(
            {"detail": "Update operation is not allowed for topics."},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def destroy(
        self: "TopicViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Delete operation is not allowed for public endpoints."""
        return Response(
            {"detail": _("Delete operation is not allowed for topics.")},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class SectionViewSet(viewsets.ModelViewSet):
    """ViewSet for managing sections under topics."""

    serializer_class = ContentNodeListSerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend]
    filterset_class = SectionListFilter

    def get_queryset(self: "SectionViewSet") -> QuerySet[ContentNode]:
        """Get sections for a specific topic."""
        topic_id = self.kwargs.get("topic_pk")
        queryset = (
            ContentNode.objects.filter(
                type="section",
                parent_id=topic_id,
            )
            .select_related("parent", "parent__topic_meta")
            .prefetch_related("section_meta")
            .order_by("created_at")
        )
        # Filter for only published content
        queryset = get_latest_published_versions(ContentNode, queryset)
        if self.action == "retrieve":
            latest_published_folders = get_latest_published_versions(
                ContentNode,
                ContentNode.objects.filter(type="folder", is_archived=False),
            ).prefetch_related("datasets")
            # Prefetch children hierarchy for detail view
            queryset = queryset.prefetch_related(
                Prefetch("children", queryset=latest_published_folders),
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

    def create(
        self: "SectionViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Create operation is not allowed for public endpoints."""
        return Response(
            {"detail": _("Create operation is not allowed for sections.")},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def update(
        self: "SectionViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Update operation is not allowed for public endpoints."""
        return Response(
            {"detail": _("Update operation is not allowed for sections.")},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def partial_update(
        self: "SectionViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Partial update operation is not allowed for public endpoints."""
        return Response(
            {"detail": _("Update operation is not allowed for sections.")},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def destroy(
        self: "SectionViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Delete operation is not allowed for public endpoints."""
        return Response(
            {"detail": _("Delete operation is not allowed for sections.")},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class MinistryPlanningIndicatorsSectionView(APIView):
    """Public single-object endpoint for the Ministry Planning Indicators section.

    Avoids requiring a topic id from clients; returns the same payload shape as
    ``GET .../topics/<topic_id>/sections/<section_id>/`` for the MPI section only.
    """

    permission_classes = [AllowAny]

    def get(
        self: "MinistryPlanningIndicatorsSectionView",
        request: Request,
    ) -> Response:
        """Return the published MPI section, or 404 if none."""
        queryset = ContentNode.objects.filter(
            type="section",
            section_meta__section_role=SectionRole.MINISTRY_PLANNING_INDICATORS,
        ).select_related("parent", "parent__topic_meta")

        queryset = get_latest_published_versions(ContentNode, queryset)

        latest_published_folders = get_latest_published_versions(
            ContentNode,
            ContentNode.objects.filter(type="folder", is_archived=False),
        ).prefetch_related("datasets")

        queryset = queryset.prefetch_related(
            Prefetch("children", queryset=latest_published_folders),
            "section_meta",
        )

        section = queryset.first()
        if not section:
            return Response(
                {"detail": _("Ministry Planning Indicators section is not available.")},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ContentNodeDetailSerializer(section)
        return Response(serializer.data)


class FolderViewSet(viewsets.ModelViewSet):
    """ViewSet for managing folders under sections."""

    serializer_class = ContentNodeListSerializer
    permission_classes = [AllowAny]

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
        # Filter for only published content
        queryset = get_latest_published_versions(ContentNode, queryset)
        if self.action == "retrieve":
            latest_published_datasets = get_latest_published_versions(
                Dataset,
                Dataset.objects.filter(node__isnull=False),
            )
            # Prefetch datasets for detail view
            queryset = queryset.prefetch_related(
                Prefetch("datasets", queryset=latest_published_datasets),
            )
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

    def create(
        self: "FolderViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Create operation is not allowed for public endpoints."""
        return Response(
            {"detail": _("Create operation is not allowed for folders.")},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def update(
        self: "FolderViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Update operation is not allowed for public endpoints."""
        return Response(
            {"detail": _("Update operation is not allowed for folders.")},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def partial_update(
        self: "FolderViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Partial update operation is not allowed for public endpoints."""
        return Response(
            {"detail": _("Update operation is not allowed for folders.")},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def destroy(
        self: "FolderViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Delete operation is not allowed for public endpoints."""
        return Response(
            {"detail": _("Delete operation is not allowed for folders.")},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class BaseContentNodeTypedView:
    """Mixin to provide typed ContentNode access for flat endpoints."""

    node_type: str = ""

    def get_node_type(self: "BaseContentNodeTypedView") -> str:
        """Return expected ContentNode type for the endpoint."""
        return self.node_type

    def get_typed_queryset(
        self: "BaseContentNodeTypedView",
        include_archived: bool = False,
    ) -> QuerySet[ContentNode]:
        """Return queryset filtered by configured node type."""
        queryset = ContentNode.objects.filter(type=self.get_node_type())
        if not include_archived:
            queryset = queryset.filter(is_archived=False)
        return queryset

    def get_typed_object(
        self: "BaseContentNodeTypedView",
        object_id: str,
    ) -> ContentNode:
        """Get typed ContentNode object or raise not found."""
        return get_object_or_404(
            ContentNode,
            id=object_id,
            type=self.get_node_type(),
        )


class ContentNodeAdminListCreateView(BaseContentNodeTypedView, ListCreateAPIView):
    """Flat admin list/create endpoint for a specific ContentNode type."""

    pagination_class = LimitOffsetPagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = ContentNodeAdminFilter

    def get_permissions(self: "ContentNodeAdminListCreateView") -> list[BasePermission]:
        """Return permission classes based on method."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "content.contentnode.read_contentnode",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "content.contentnode.write_contentnode",
                access_context="EMPLOYEE",
            ),
        ]

    def get_queryset(self: "ContentNodeAdminListCreateView") -> QuerySet[ContentNode]:
        """Return typed queryset for admin list."""
        return self.get_typed_queryset(include_archived=False).order_by("-created_at")

    def get_serializer_class(
        self: "ContentNodeAdminListCreateView",
    ) -> type[serializers.ModelSerializer]:
        """Return serializer based on request method."""
        if self.request.method == "POST":
            return ContentNodeCreateSerializer
        return ContentNodeListSerializer

    def get_serializer_context(
        self: "ContentNodeAdminListCreateView",
    ) -> dict[str, Any]:
        """Inject node type for create/update validation."""
        context = super().get_serializer_context()
        context["node_type"] = self.get_node_type()
        return context

    def perform_create(
        self: "ContentNodeAdminListCreateView",
        serializer: ContentNodeCreateSerializer,
    ) -> None:
        """Create typed ContentNode while enforcing parent constraints."""
        node_type = self.get_node_type()
        parent = serializer.validated_data.get("parent")

        if node_type == "topic":
            node = serializer.save(type=node_type, parent=None)
        elif node_type == "section":
            if not parent or parent.type != "topic":
                raise ValidationError(
                    {"parent": [_("Sections must have a topic parent.")]},
                    code="invalid_parent",
                )
            node = serializer.save(type=node_type, parent=parent)
        elif node_type == "folder":
            if not parent or parent.type != "section":
                raise ValidationError(
                    {"parent": [_("Folders must have a section parent.")]},
                    code="invalid_parent",
                )
            node = serializer.save(type=node_type, parent=parent)
        else:
            raise ValidationError(
                {"type": [_("Invalid content node type.")]},
                code="invalid_type",
            )
        logger.info(
            "Content node created",
            extra={
                "event": "content.node.created",
                "node_id": str(node.id),
                "node_type": node_type,
                "parent_id": str(node.parent_id) if node.parent_id else None,
            },
        )
        audit_log(
            actor=self.request.user,
            action="created",
            module=_NODE_TYPE_TO_AUDIT_MODULE.get(node_type, AuditModuleChoices.TOPIC),
            request=self.request,
            content_object=node,
            data_after=build_audit_snapshot(node),
        )


class ContentNodeAdminRetrieveUpdateDestroyView(
    BaseContentNodeTypedView,
    RetrieveUpdateDestroyAPIView,
):
    """Flat admin retrieve/update/delete endpoint for a specific ContentNode type."""

    lookup_field = "id"

    def get_permissions(
        self: "ContentNodeAdminRetrieveUpdateDestroyView",
    ) -> list[BasePermission]:
        """Return permission classes based on action."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "content.contentnode.read_contentnode",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "content.contentnode.write_contentnode",
                access_context="EMPLOYEE",
            ),
        ]

    def get_queryset(
        self: "ContentNodeAdminRetrieveUpdateDestroyView",
    ) -> QuerySet[ContentNode]:
        """Return typed queryset for retrieve/update/delete."""
        return self.get_typed_queryset(include_archived=False)

    def get_serializer_class(
        self: "ContentNodeAdminRetrieveUpdateDestroyView",
    ) -> type[serializers.ModelSerializer]:
        """Return serializer based on request method."""
        if self.request.method in ["PUT", "PATCH"]:
            return ContentNodeCreateSerializer
        return ContentNodeDetailSerializer

    def get_serializer_context(
        self: "ContentNodeAdminRetrieveUpdateDestroyView",
    ) -> dict[str, Any]:
        """Inject node type for create/update validation."""
        context = super().get_serializer_context()
        context["node_type"] = self.get_node_type()
        return context

    def update(
        self: "ContentNodeAdminRetrieveUpdateDestroyView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Update a ContentNode with workflow/versioning guards."""
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        workflow_instance = get_workflow_instance_for_content(
            ContentNode,
            str(instance.id),
        )

        if workflow_instance:
            if workflow_instance.status == WorkflowExecutionStatusChoices.COMPLETED:
                serializer = self.get_serializer(
                    instance,
                    data=request.data,
                    partial=partial,
                    context={"request": request, "node_type": self.get_node_type()},
                )
                serializer.is_valid(raise_exception=True)
                new_node = create_content_node_version_for_update(
                    instance,
                    request.user,
                    serializer.validated_data,
                    request=request,
                )
                logger.info(
                    "Content node version created from published node update",
                    extra={
                        "event": "content.node.version_created_for_update",
                        "source_node_id": str(instance.id),
                        "new_node_id": str(new_node.id),
                        "node_type": self.get_node_type(),
                    },
                )
                detail_serializer = ContentNodeDetailSerializer(new_node)
                return Response(detail_serializer.data, status=status.HTTP_200_OK)

            if workflow_instance.status in [
                WorkflowExecutionStatusChoices.SUBMITTED,
                WorkflowExecutionStatusChoices.ACTIVE,
                WorkflowExecutionStatusChoices.PAUSED,
            ]:
                logger.warning(
                    "Content node update blocked by active workflow",
                    extra={
                        "event": "content.node.update.blocked.workflow_active",
                        "node_id": str(instance.id),
                        "node_type": self.get_node_type(),
                        "workflow_status": workflow_instance.status,
                    },
                )
                raise ValidationError(
                    {
                        "detail": _(
                            "Cannot update content node while it is in workflow review. "
                            "Withdraw or cancel the workflow first.",
                        ),
                    },
                    code="workflow_active",
                )

        serializer = self.get_serializer(
            instance,
            data=request.data,
            partial=partial,
            context={"request": request, "node_type": self.get_node_type()},
        )
        serializer.is_valid(raise_exception=True)
        _snapshot_before = build_audit_snapshot(instance)
        updated_instance = serializer.save()
        _db, _da = diff_snapshots(
            _snapshot_before,
            build_audit_snapshot(updated_instance),
        )
        logger.info(
            "Content node updated",
            extra={
                "event": "content.node.updated",
                "node_id": str(updated_instance.id),
                "node_type": self.get_node_type(),
                "changed_fields_count": len(_da),
            },
        )
        audit_log(
            actor=request.user,
            action="updated",
            module=_NODE_TYPE_TO_AUDIT_MODULE.get(
                self.get_node_type(),
                AuditModuleChoices.TOPIC,
            ),
            request=request,
            content_object=updated_instance,
            data_before=_db,
            data_after=_da,
        )
        detail_serializer = ContentNodeDetailSerializer(updated_instance)
        return Response(detail_serializer.data)

    def destroy(
        self: "ContentNodeAdminRetrieveUpdateDestroyView",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Delete ContentNode only when not actively in workflow review.

        Prevents deletion of published versions if any version in the chain
        is submitted, active, or paused.

        Before deletion, cleans up all references:
        - KPIPlacement records (GenericForeignKey)
        - KPIWithTrendsPlacement records where place is ContentNode (GenericForeignKey)
        - Dashboard records where entity is ContentNode (GenericForeignKey)

        Deletion is also blocked if any descendant ContentNode **or** related
        dataset, dashboard, KPI, or KPIWithTrends (under this node's subtree) has
        a workflow in submitted/active/paused state.

        Note: ForeignKey relationships with CASCADE are handled automatically:
        - KPIWithTrendsPlacement.topic (CASCADE - deletes placement)
        - Dataset.node (CASCADE - deletes dataset)
        - CalendarEvent.topic (CASCADE - deletes event)
        - CalendarEvent.section (SET_NULL - sets section to null)
        """
        instance = self.get_object()
        workflow_instance = get_workflow_instance_for_content(
            ContentNode,
            str(instance.id),
        )

        # Check if this specific instance is in active workflow
        if workflow_instance and workflow_instance.status in [
            WorkflowExecutionStatusChoices.SUBMITTED,
            WorkflowExecutionStatusChoices.ACTIVE,
            WorkflowExecutionStatusChoices.PAUSED,
        ]:
            logger.warning(
                "Content node delete blocked by active workflow",
                extra={
                    "event": "content.node.delete.blocked.workflow_active",
                    "node_id": str(instance.id),
                    "node_type": instance.type,
                    "workflow_status": workflow_instance.status,
                },
            )
            raise ValidationError(
                {
                    "detail": _(
                        "Cannot delete content node while it is in workflow review. "
                        "Cancel or withdraw the workflow first.",
                    ),
                },
                code="workflow_active",
            )

        # If this is a published version, check if any newer version exists:
        # - In workflow review (submitted, active, paused)
        # - Or as a newer draft/non-archived version
        if (
            workflow_instance
            and workflow_instance.status == WorkflowExecutionStatusChoices.COMPLETED
        ):
            # Block if any newer version in the chain is currently under review
            blocking_instance = check_active_workflow_in_version_chain(instance)
            if blocking_instance:
                logger.warning(
                    "Content node delete blocked by newer version in active workflow",
                    extra={
                        "event": "content.node.delete.blocked.active_version_in_chain",
                        "node_id": str(instance.id),
                        "node_type": instance.type,
                    },
                )
                raise ValidationError(
                    (
                        "Cannot delete published ContentNode version while a newer version "
                        "is in workflow review. Cancel or withdraw the newer version's workflow first."
                    ),
                    code="active_version_in_chain",
                )
            # Block if there is any newer, non-archived version (draft or otherwise)
            if has_newer_unarchived_version_in_chain(instance):
                logger.warning(
                    "Content node delete blocked by newer draft version",
                    extra={
                        "event": "content.node.delete.blocked.newer_draft",
                        "node_id": str(instance.id),
                        "node_type": instance.type,
                    },
                )
                raise ValidationError(
                    {
                        "detail": _(
                            "Cannot delete published content node while a newer draft "
                            "version exists. Delete or update the newer version first.",
                        ),
                    },
                    code="newer_draft_in_chain",
                )
        # Check if any descendant ContentNode is in active workflow
        # Since parent uses CASCADE delete, deleting parent would delete children,
        # which would orphan their workflow instances
        child_blocking_instance = check_active_workflow_in_children(instance)
        if child_blocking_instance:
            child_name = (
                child_blocking_instance.content_object.name_en
                if child_blocking_instance.content_object
                else child_blocking_instance.object_id
            )

            logger.warning(
                "Content node delete blocked by child in active workflow",
                extra={
                    "event": "content.node.delete.blocked.child_in_workflow",
                    "node_id": str(instance.id),
                    "node_type": instance.type,
                    "child_object_id": str(child_blocking_instance.object_id),
                },
            )
            raise ValidationError(
                {
                    "detail": _(
                        "Cannot delete ContentNode while child '%(child_name)s' is in workflow review. "
                        "Cancel or withdraw the child's workflow first.",
                    )
                    % {
                        "child_name": child_name,
                    },
                },
                code="child_in_workflow",
            )

        # Datasets (per folder), dashboards, KPI / KPIWithTrends placements under this subtree
        related_blocking_instance = check_active_workflow_on_related_content_under_node(
            instance,
        )
        if related_blocking_instance:
            related = related_blocking_instance.content_object
            related_label = (
                getattr(related, "name_en", None) or str(related)
                if related
                else related_blocking_instance.object_id
            )
            logger.warning(
                "Content node delete blocked by related content in active workflow",
                extra={
                    "event": "content.node.delete.blocked.related_content_in_workflow",
                    "node_id": str(instance.id),
                    "node_type": instance.type,
                    "related_object_id": str(related_blocking_instance.object_id),
                    "related_content_type": (
                        related_blocking_instance.content_type.model
                        if related_blocking_instance.content_type
                        else None
                    ),
                },
            )
            raise ValidationError(
                {
                    "detail": _(
                        "Cannot delete ContentNode while related content "
                        "'%(related_label)s' (workflow for %(content_type)s) "
                        "is in workflow review. Cancel or withdraw that workflow first.",
                    )
                    % {
                        "related_label": related_label,
                        "content_type": related_blocking_instance.content_type.model,
                    },
                },
                code="related_content_in_workflow",
            )

        # Clean up GenericForeignKey relationships before deletion
        _cleanup_content_node_references_on_delete(instance)

        audit_log(
            actor=request.user,
            action="deleted",
            module=_NODE_TYPE_TO_AUDIT_MODULE.get(
                instance.type,
                AuditModuleChoices.TOPIC,
            ),
            request=request,
            content_object=instance,
            data_before=build_audit_snapshot(instance),
        )
        logger.info(
            "Content node deleted",
            extra={
                "event": "content.node.deleted",
                "node_id": str(instance.id),
                "node_type": instance.type,
            },
        )

        return super().destroy(request, *args, **kwargs)


class ContentNodeSubmitToWorkflowView(BaseContentNodeTypedView, APIView):
    """Submit a typed ContentNode to workflow."""

    def get_permissions(
        self: "ContentNodeSubmitToWorkflowView",
    ) -> list[BasePermission]:
        """Require write permission and ownership."""
        return [
            HasPermissionWithContext(
                "content.contentnode.write_contentnode",
                access_context="EMPLOYEE",
            ),
        ]

    def post(
        self: "ContentNodeSubmitToWorkflowView",
        request: Request,
        id: str,
    ) -> Response:
        """Submit ContentNode to workflow for review."""
        node = ContentNode.objects.filter(
            id=id,
            type=self.get_node_type(),
            is_archived=False,
        ).first()
        if not node:
            logger.warning(
                "Content node workflow submit failed: node not found",
                extra={
                    "event": "content.node.workflow_submit.failed.not_found",
                    "node_id": str(id),
                    "node_type": self.get_node_type(),
                },
            )
            raise ValidationError(
                {"id": ["Content node not found."]},
                code="not_found",
            )

        self.check_object_permissions(request, node)
        submit_content_to_workflow(node, request.user, request=request)
        logger.info(
            "Content node submitted to workflow",
            extra={
                "event": "content.node.workflow_submitted",
                "node_id": str(node.id),
                "node_type": self.get_node_type(),
            },
        )
        audit_log(
            actor=request.user,
            action="submitted_to_workflow",
            module=_NODE_TYPE_TO_AUDIT_MODULE.get(
                self.get_node_type(),
                AuditModuleChoices.TOPIC,
            ),
            request=request,
            content_object=node,
            data_after=build_audit_snapshot(node),
        )
        return Response(
            {"detail": _("Content node submitted to workflow successfully.")},
            status=status.HTTP_201_CREATED,
        )


class TopicAdminListCreateView(ContentNodeAdminListCreateView):
    """Admin list/create for topics."""

    node_type = "topic"


class TopicAdminRetrieveUpdateDestroyView(ContentNodeAdminRetrieveUpdateDestroyView):
    """Admin retrieve/update/delete for topics."""

    node_type = "topic"


class TopicSubmitToWorkflowView(ContentNodeSubmitToWorkflowView):
    """Submit topic to workflow."""

    node_type = "topic"


class SectionAdminListCreateView(ContentNodeAdminListCreateView):
    """Admin list/create for sections."""

    node_type = "section"


class SectionAdminRetrieveUpdateDestroyView(ContentNodeAdminRetrieveUpdateDestroyView):
    """Admin retrieve/update/delete for sections."""

    node_type = "section"


class SectionSubmitToWorkflowView(ContentNodeSubmitToWorkflowView):
    """Submit section to workflow."""

    node_type = "section"


class FolderAdminListCreateView(ContentNodeAdminListCreateView):
    """Admin list/create for folders."""

    node_type = "folder"


class FolderAdminRetrieveUpdateDestroyView(ContentNodeAdminRetrieveUpdateDestroyView):
    """Admin retrieve/update/delete for folders."""

    node_type = "folder"


class FolderSubmitToWorkflowView(ContentNodeSubmitToWorkflowView):
    """Submit folder to workflow."""

    node_type = "folder"


class ContentTreeView(ListCreateAPIView):
    """View for retrieving the full content hierarchy or sub-tree for a specific node."""

    serializer_class = ContentTreeSerializer

    def get_queryset(self: "ContentTreeView") -> QuerySet[ContentNode]:
        """Get content tree queryset based on optional node_id parameter."""
        node_id = self.request.query_params.get("node_id")

        if node_id:
            # Return sub-tree starting from the specified node
            return get_latest_published_versions(
                ContentNode,
                ContentNode.objects.filter(id=node_id, is_archived=False),
            ).prefetch_related(
                "children__children__datasets",
                "topic_meta",
                "children__section_meta",
            )
        else:
            # Return full tree (all topics) with metadata for topics and their sections
            return (
                get_latest_published_versions(
                    ContentNode,
                    ContentNode.objects.filter(type="topic", is_archived=False),
                )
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
                    {
                        "detail": _("Node with id '%(node_id)s' not found.")
                        % {"node_id": node_id},
                    },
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
                    {"detail": [_("From level must be between 1 and 4.")]},
                    code="invalid",
                )
        else:
            # If only `to` is provided, default `from` to 1
            from_level = 1

        if to_param:
            to_level = int(to_param)
            if to_level < 1 or to_level > 4:
                raise serializers.ValidationError(
                    {"detail": [_("To level must be between 1 and 4.")]},
                    code="invalid",
                )
        else:
            # If only `from` is provided, default `to` to 4 (leaf level)
            to_level = 4

        # Validate range
        if from_level > to_level:
            raise serializers.ValidationError(
                {"detail": [_("From level must be less than or equal to to level.")]},
                code="invalid",
            )

    except (ValueError, TypeError):
        raise serializers.ValidationError(
            {"detail": [_("Level parameters must be valid integers between 1 and 4.")]},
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
        queryset = get_latest_published_versions(
            ContentNode,
            ContentNode.objects.filter(type="topic", is_archived=False),
        )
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
        queryset = get_latest_published_versions(
            ContentNode,
            ContentNode.objects.filter(type="section", is_archived=False),
        )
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
        queryset = get_latest_published_versions(
            ContentNode,
            ContentNode.objects.filter(type="folder", is_archived=False),
        )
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
            base_queryset = get_latest_published_versions(
                ContentNode,
                ContentNode.objects.filter(is_archived=False),
            ).select_related(*select_related)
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

        dashboards = get_latest_published_versions(
            Dashboard,
            Dashboard.objects.filter(
                content_type=contentnode_ct,
                object_id__in=node_ids,
            ),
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
        ).filter(node__isnull=False)
        datasets = get_latest_published_versions(Dataset, datasets)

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


class TopicMetadataViewSet(viewsets.ReadOnlyModelViewSet):
    """Public ViewSet for viewing topic metadata (published topics only)."""

    serializer_class = TopicMetadataSerializer
    permission_classes = [AllowAny]

    def get_queryset(self: "TopicMetadataViewSet") -> QuerySet[TopicMetadata]:
        """Get metadata for a specific published topic."""
        topic_id = self.kwargs.get("topic_pk")
        # Filter for only published topics
        published_topics = get_latest_published_versions(
            ContentNode,
            ContentNode.objects.filter(type="topic", is_archived=False),
        )
        if topic_id and str(topic_id) not in [str(t.id) for t in published_topics]:
            return TopicMetadata.objects.none()
        return TopicMetadata.objects.filter(node_id=topic_id)

    def get_serializer_context(self: "TopicMetadataViewSet") -> dict:
        """Add node to serializer context."""
        context = super().get_serializer_context()
        topic_id = self.kwargs.get("topic_pk")
        if topic_id:
            # Only allow access to published topics
            published_topics = get_latest_published_versions(
                ContentNode,
                ContentNode.objects.filter(type="topic", is_archived=False),
            )
            topic = get_object_or_404(
                published_topics,
                id=topic_id,
            )
            context["node"] = topic
        return context


class TopicMetadataAdminViewSet(viewsets.ModelViewSet):
    """Admin ViewSet for managing topic metadata (full CRUD)."""

    serializer_class = TopicMetadataSerializer

    def get_permissions(self: "TopicMetadataAdminViewSet") -> list[BasePermission]:
        """Return permission classes based on method."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "content.contentnode.read_contentnode",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "content.contentnode.write_contentnode",
                access_context="EMPLOYEE",
            ),
        ]

    def get_queryset(self: "TopicMetadataAdminViewSet") -> QuerySet[TopicMetadata]:
        """Get metadata for a specific topic (admin - all topics)."""
        topic_id = self.kwargs.get("topic_id")
        return TopicMetadata.objects.filter(node_id=topic_id)

    def get_serializer_context(self: "TopicMetadataAdminViewSet") -> dict:
        """Add node to serializer context."""
        context = super().get_serializer_context()
        topic_id = self.kwargs.get("topic_id")
        if topic_id:
            topic = get_object_or_404(ContentNode, id=topic_id, type="topic")
            context["node"] = topic
        return context

    def perform_create(
        self: "TopicMetadataAdminViewSet",
        serializer: TopicMetadataSerializer,
    ) -> None:
        """Create metadata for a topic."""
        topic_id = self.kwargs.get("topic_id")
        topic = get_object_or_404(ContentNode, id=topic_id, type="topic")
        serializer.save(node=topic)

    def destroy(
        self: "TopicMetadataAdminViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Prevent deletion of topic metadata.

        Metadata should be updated, not deleted. To remove data, update fields to null/empty.
        """
        return Response(
            {
                "detail": _(
                    "Deletion of metadata is not allowed. Update fields to null/empty instead.",
                ),
            },
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class SectionMetadataViewSet(viewsets.ReadOnlyModelViewSet):
    """Public ViewSet for viewing section metadata (published sections only)."""

    serializer_class = SectionMetadataSerializer
    permission_classes = [AllowAny]

    def get_queryset(self: "SectionMetadataViewSet") -> QuerySet[SectionMetadata]:
        """Get metadata for a specific published section."""
        section_id = self.kwargs.get("section_pk")
        # Filter for only published sections
        published_sections = get_latest_published_versions(
            ContentNode,
            ContentNode.objects.filter(type="section", is_archived=False),
        )
        if section_id and str(section_id) not in [
            str(s.id) for s in published_sections
        ]:
            return SectionMetadata.objects.none()
        return SectionMetadata.objects.filter(node_id=section_id)

    def get_serializer_context(self: "SectionMetadataViewSet") -> dict:
        """Add node to serializer context."""
        context = super().get_serializer_context()
        section_id = self.kwargs.get("section_pk")
        if section_id:
            # Only allow access to published sections
            published_sections = get_latest_published_versions(
                ContentNode,
                ContentNode.objects.filter(type="section", is_archived=False),
            )
            section = get_object_or_404(
                published_sections,
                id=section_id,
            )
            context["node"] = section
        return context


class SectionMetadataAdminViewSet(viewsets.ModelViewSet):
    """Admin ViewSet for managing section metadata (full CRUD)."""

    serializer_class = SectionMetadataSerializer

    def get_permissions(self: "SectionMetadataAdminViewSet") -> list[BasePermission]:
        """Return permission classes based on method."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "content.contentnode.read_contentnode",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "content.contentnode.write_contentnode",
                access_context="EMPLOYEE",
            ),
        ]

    def get_queryset(self: "SectionMetadataAdminViewSet") -> QuerySet[SectionMetadata]:
        """Get metadata for a specific section (admin - all sections)."""
        section_id = self.kwargs.get("section_id")
        return SectionMetadata.objects.filter(node_id=section_id)

    def get_serializer_context(self: "SectionMetadataAdminViewSet") -> dict:
        """Add node to serializer context."""
        context = super().get_serializer_context()
        section_id = self.kwargs.get("section_id")
        if section_id:
            section = get_object_or_404(ContentNode, id=section_id, type="section")
            context["node"] = section
        return context

    def perform_create(
        self: "SectionMetadataAdminViewSet",
        serializer: SectionMetadataSerializer,
    ) -> None:
        """Create metadata for a section."""
        section_id = self.kwargs.get("section_id")
        section = get_object_or_404(ContentNode, id=section_id, type="section")
        serializer.save(node=section)

    def destroy(
        self: "SectionMetadataAdminViewSet",
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        """Prevent deletion of section metadata.

        Metadata should be updated, not deleted. To remove data, update fields to null/empty.
        """
        return Response(
            {
                "detail": _(
                    "Deletion of metadata is not allowed. Update fields to null/empty instead.",
                ),
            },
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


def _published_folder_ids_queryset() -> QuerySet[ContentNode]:
    """Return latest published folder ContentNode ids as a queryset."""
    return get_latest_published_versions(
        ContentNode,
        ContentNode.objects.filter(type="folder", is_archived=False),
    )


class TableMetadataAdminViewSet(viewsets.ModelViewSet):
    """Admin CRUD for table metadata (one folder per row + related concepts)."""

    serializer_class = TableMetadataSerializer
    filter_backends = [DjangoFilterBackend]
    filterset_class = TableMetadataFilter
    pagination_class = LimitOffsetPagination

    def get_permissions(self: "TableMetadataAdminViewSet") -> list[BasePermission]:
        """Return permission classes based on method."""
        if self.request.method == "GET":
            return [
                HasPermissionWithContext(
                    "content.contentnode.read_contentnode",
                    access_context="EMPLOYEE",
                ),
            ]
        return [
            HasPermissionWithContext(
                "content.contentnode.write_contentnode",
                access_context="EMPLOYEE",
            ),
        ]

    def get_queryset(self: "TableMetadataAdminViewSet") -> QuerySet[TableMetadata]:
        """All table metadata rows for admin."""
        return (
            TableMetadata.objects.all()
            .select_related("folder")
            .prefetch_related("related_concepts")
            .order_by("-created_at")
        )

    def perform_create(
        self: "TableMetadataAdminViewSet",
        serializer: TableMetadataSerializer,
    ) -> None:
        """Create table metadata + write audit log."""
        instance = serializer.save()
        audit_log(
            actor=self.request.user,
            action="created",
            module=AuditModuleChoices.TABLE_METADATA,
            request=self.request,
            content_object=instance,
            data_after=build_audit_snapshot(instance),
        )

    def perform_update(
        self: "TableMetadataAdminViewSet",
        serializer: TableMetadataSerializer,
    ) -> None:
        """Update table metadata + write audit log."""
        instance = serializer.instance
        _snapshot_before = build_audit_snapshot(instance)
        updated_instance = serializer.save()
        _db, _da = diff_snapshots(
            _snapshot_before,
            build_audit_snapshot(updated_instance),
        )
        audit_log(
            actor=self.request.user,
            action="updated",
            module=AuditModuleChoices.TABLE_METADATA,
            request=self.request,
            content_object=updated_instance,
            data_before=_db,
            data_after=_da,
        )

    def perform_destroy(
        self: "TableMetadataAdminViewSet",
        instance: TableMetadata,
    ) -> None:
        """Delete table metadata + write audit log."""
        _snapshot_before = build_audit_snapshot(instance)
        super().perform_destroy(instance)
        audit_log(
            actor=self.request.user,
            action="deleted",
            module=AuditModuleChoices.TABLE_METADATA,
            request=self.request,
            content_object=instance,
            data_before=_snapshot_before,
        )


class TableMetadataPublicViewSet(viewsets.ReadOnlyModelViewSet):
    """Public read-only table metadata whose folder is published."""

    serializer_class = TableMetadataSerializer
    permission_classes = [AllowAny]
    filter_backends = [DjangoFilterBackend]
    filterset_class = TableMetadataFilter

    def get_queryset(self: "TableMetadataPublicViewSet") -> QuerySet[TableMetadata]:
        """Only rows whose linked folder is in the latest published set."""
        published_folders = _published_folder_ids_queryset()
        return (
            TableMetadata.objects.filter(folder__in=published_folders)
            .select_related("folder")
            .prefetch_related("related_concepts")
            .order_by("-created_at")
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
                    "config.populationglobalvariables.write_populationglobalvariables",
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
            {"detail": _("Create operation is not allowed for governorates.")},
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
            {"detail": _("Delete operation is not allowed for governorates.")},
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
        published_datasets_count = get_latest_published_versions(
            Dataset,
            Dataset.objects.filter(node__isnull=False),
        ).count()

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


class TopicFollowView(APIView):
    """View for following/unfollowing topics."""

    permission_classes = [IsAuthenticated]

    def post(self: "TopicFollowView", request: Request, topic_id: str) -> Response:
        """Follow a topic.

        POST /api/v1/content/topics/<topic_id>/follow/

        Only users with a provider that allows citizen context can follow topics.

        Args:
            request: HTTP request
            topic_id: Topic ID to follow

        Returns:
            Response with TopicFollow data
        """
        # Check if the identity provider account used for authentication allows citizen context
        identity_id = getattr(request, "identity_id", None)
        if not identity_id:
            return Response(
                {
                    "detail": _("Identity information not found in request."),
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        identity_account = IdentityProviderAccount.objects.filter(
            id=identity_id,
            user=request.user,
            is_active=True,
        ).first()

        if not identity_account:
            return Response(
                {
                    "detail": _("Identity account not found or inactive."),
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        if not identity_account.allows_citizen_context:
            return Response(
                {
                    "detail": _(
                        "Only users with a provider that allows citizen context can follow topics.",
                    ),
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = TopicFollowCreateSerializer(
            data={"topic_id": topic_id},
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        topic_follow = serializer.save()

        return Response(
            TopicFollowListSerializer(topic_follow).data,
            status=status.HTTP_201_CREATED,
        )

    def delete(
        self: "TopicFollowView",
        request: Request,
        topic_id: str,
    ) -> Response:
        """Unfollow a topic.

        DELETE /api/v1/content/topics/<topic_id>/follow/

        Args:
            request: HTTP request
            topic_id: Topic ID to unfollow

        Returns:
            Empty response with 204 status
        """
        topic = get_object_or_404(ContentNode, id=topic_id, type="topic")

        try:
            topic_follow = TopicFollow.objects.get(user=request.user, topic=topic)
            topic_follow.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        except TopicFollow.DoesNotExist:
            return Response(
                {"detail": _("You are not following this topic.")},
                status=status.HTTP_404_NOT_FOUND,
            )


class UserTopicFollowsView(APIView):
    """View for listing topics the current user follows."""

    permission_classes = [IsAuthenticated]

    def get(self: "UserTopicFollowsView", request: Request) -> Response:
        """Get all topics the current user follows.

        GET /api/v1/content/my-follows/

        Returns:
            Response with list of TopicFollow objects
        """
        topic_follows = TopicFollow.objects.filter(user=request.user).select_related(
            "topic",
        )
        serializer = TopicFollowListSerializer(topic_follows, many=True)
        return Response(serializer.data)
