"""Serializers for content app models."""

import re
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from workflow.utils import get_latest_published_versions

from .models import (
    ContentNode,
    District,
    Governorate,
    Region,
    SectionMetadata,
    SectionRole,
    TableMetadata,
    TableMetadataRelatedConcept,
    TopicFollow,
    TopicMetadata,
)


def _get_published_dashboards_queryset(queryset: Any) -> Any:
    """Return latest published dashboards from a base queryset."""
    from superset_integration.models import Dashboard

    return get_latest_published_versions(Dashboard, queryset)


def _serialize_dashboard(dashboard: Any) -> dict:
    """Serialize a Dashboard instance to a provider-agnostic dictionary.

    Args:
        dashboard: Dashboard instance from superset_integration.models

    Returns:
        Dictionary with dashboard fields: id, name_en, name_ar, providers, is_published
    """
    configs = list(
        dashboard.provider_configs.filter(is_active=True).values(
            "id",
            "provider",
            "language",
            "embed_type",
            "external_id",
            "embed_payload",
        ),
    )
    return {
        "id": dashboard.id,
        "name_en": dashboard.name_en,
        "name_ar": dashboard.name_ar,
        "providers": configs,
        "is_published": dashboard.is_published,
    }


class TopicMetadataListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for topic metadata in list views."""

    class Meta:
        """Meta options."""

        model = TopicMetadata
        fields = [
            "id",
            "icon",
        ]
        read_only_fields = ["id", "icon"]


class SectionMetadataListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for section metadata in list views."""

    class Meta:
        """Meta options."""

        model = SectionMetadata
        fields = [
            "id",
            "section_role",
            "icon",
        ]
        read_only_fields = ["id", "section_role", "icon"]


class ContentNodeParentSerializer(serializers.ModelSerializer):
    """Lightweight serializer for parent nodes (no nested parent to avoid recursion).

    Includes basic node information and metadata (topic_metadata or section_metadata).
    Used for nested parent representation in detail views.
    """

    topic_metadata = serializers.SerializerMethodField()
    section_metadata = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = ContentNode
        fields = [
            "id",
            "type",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "topic_metadata",
            "section_metadata",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_topic_metadata(
        self: "ContentNodeParentSerializer",
        obj: ContentNode,
    ) -> dict | None:
        """Get topic metadata if parent is a topic."""
        if obj.type == "topic" and hasattr(obj, "topic_meta"):
            return TopicMetadataListSerializer(obj.topic_meta).data
        return None

    def get_section_metadata(
        self: "ContentNodeParentSerializer",
        obj: ContentNode,
    ) -> dict | None:
        """Get section metadata if parent is a section."""
        if obj.type == "section" and hasattr(obj, "section_meta"):
            return SectionMetadataListSerializer(obj.section_meta).data
        return None


class ContentNodeListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing content nodes."""

    children_count = serializers.SerializerMethodField()
    has_metadata = serializers.SerializerMethodField()
    topic_metadata = serializers.SerializerMethodField()
    section_metadata = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    created_by = serializers.SerializerMethodField()

    def get_created_by(
        self: "ContentNodeListSerializer",
        obj: ContentNode,
    ) -> dict | None:
        """Get created_by user information."""
        from superset_integration.serializers import UserSerializer

        if obj.created_by:
            return UserSerializer(obj.created_by).data
        return None

    class Meta:
        """Meta options."""

        model = ContentNode
        fields = [
            "id",
            "type",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "parent",
            "children_count",
            "has_metadata",
            "topic_metadata",
            "section_metadata",
            "status",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_children_count(self: "ContentNodeListSerializer", obj: ContentNode) -> int:
        """Get count of direct children."""
        return obj.children.count()

    def get_has_metadata(self: "ContentNodeListSerializer", obj: ContentNode) -> bool:
        """Check if node has associated metadata."""
        if obj.type == "topic":
            return hasattr(obj, "topic_meta")
        elif obj.type == "section":
            return hasattr(obj, "section_meta")
        return False

    def get_topic_metadata(
        self: "ContentNodeListSerializer",
        obj: ContentNode,
    ) -> dict | None:
        """Get topic metadata if node is a topic."""
        if obj.type == "topic" and hasattr(obj, "topic_meta"):
            return TopicMetadataListSerializer(obj.topic_meta).data
        return None

    def get_section_metadata(
        self: "ContentNodeListSerializer",
        obj: ContentNode,
    ) -> dict | None:
        """Get section metadata (including icon) if node is a section."""
        if obj.type == "section" and hasattr(obj, "section_meta"):
            return SectionMetadataListSerializer(obj.section_meta).data
        return None

    def get_status(self: "ContentNodeListSerializer", obj: ContentNode) -> str:
        """Get workflow status of the ContentNode."""
        from workflow.models import WorkflowExecutionStatusChoices

        return obj.workflow_status or WorkflowExecutionStatusChoices.DRAFT


class ContentNodeDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for content nodes."""

    parent = ContentNodeParentSerializer(read_only=True)
    children_count = serializers.SerializerMethodField()
    folder_count = serializers.SerializerMethodField()
    dataset_count = serializers.SerializerMethodField()
    topic_metadata = serializers.SerializerMethodField()
    section_metadata = serializers.SerializerMethodField()
    children_hierarchy = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    created_by = serializers.SerializerMethodField()
    is_following = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = ContentNode
        fields = [
            "id",
            "type",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "parent",
            "metadata",
            "children_count",
            "folder_count",
            "dataset_count",
            "topic_metadata",
            "section_metadata",
            "children_hierarchy",
            "created_at",
            "updated_at",
            "status",
            "created_by",
            "is_following",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "status"]

    def get_created_by(
        self: "ContentNodeDetailSerializer",
        obj: ContentNode,
    ) -> dict | None:
        """Get created_by user information."""
        from superset_integration.serializers import UserSerializer

        if obj.created_by:
            return UserSerializer(obj.created_by).data
        return None

    def get_status(self: "ContentNodeDetailSerializer", obj: ContentNode) -> str:
        """Get workflow status of the ContentNode."""
        from workflow.models import WorkflowExecutionStatusChoices

        return obj.workflow_status or WorkflowExecutionStatusChoices.DRAFT

    def get_is_following(
        self: "ContentNodeDetailSerializer",
        obj: ContentNode,
    ) -> bool:
        """Return True if the current user is following this topic."""
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        if obj.type != "topic":
            return False
        return obj.followers.filter(user=request.user).exists()

    def get_children_count(
        self: "ContentNodeDetailSerializer",
        obj: ContentNode,
    ) -> int:
        """Get count of direct children."""
        return obj.children.count()

    def get_folder_count(self: "ContentNodeDetailSerializer", obj: ContentNode) -> int:
        """Get count of folders (only for sections)."""
        if obj.type == "section":
            return obj.children.filter(type="folder").count()
        return 0

    def get_dataset_count(self: "ContentNodeDetailSerializer", obj: ContentNode) -> int:
        """Get count of datasets (only for folders)."""
        if obj.type == "folder":
            return obj.datasets.count()
        return 0

    def get_topic_metadata(
        self: "ContentNodeDetailSerializer",
        obj: ContentNode,
    ) -> dict | None:
        """Get topic metadata if node is a topic."""
        if obj.type == "topic" and hasattr(obj, "topic_meta"):
            return TopicMetadataListSerializer(obj.topic_meta).data
        return None

    def get_section_metadata(
        self: "ContentNodeDetailSerializer",
        obj: ContentNode,
    ) -> dict | None:
        """Get section metadata if node is a section."""
        if obj.type == "section" and hasattr(obj, "section_meta"):
            return SectionMetadataSerializer(obj.section_meta).data
        return None

    def get_children_hierarchy(
        self: "ContentNodeDetailSerializer",
        obj: ContentNode,
    ) -> list | None:
        """Get nested children hierarchy based on node type."""
        from superset_integration.models import Dashboard

        # Get ContentType for ContentNode to query dashboards
        contentnode_ct = ContentType.objects.get_for_model(ContentNode)

        if obj.type == "topic":
            # Return sections with folders, datasets, and dashboards
            sections = obj.children.filter(type="section").prefetch_related(
                "children__datasets",
                "section_meta",
            )
            return [
                {
                    "id": section.id,
                    "name_en": section.name_en,
                    "name_ar": section.name_ar,
                    "description_en": section.description_en,
                    "description_ar": section.description_ar,
                    "metadata": (
                        SectionMetadataListSerializer(section.section_meta).data
                        if hasattr(section, "section_meta")
                        else None
                    ),
                    "folders": [
                        {
                            "id": folder.id,
                            "name_en": folder.name_en,
                            "name_ar": folder.name_ar,
                            "datasets": [
                                {
                                    "id": dataset.id,
                                    "name_en": dataset.name_en,
                                    "name_ar": dataset.name_ar,
                                    "superset_dataset_id": dataset.superset_dataset_id,
                                    "is_published": dataset.is_published,
                                    "selected_columns": dataset.selected_columns,
                                }
                                for dataset in folder.datasets.all()
                            ],
                            "dashboards": [
                                _serialize_dashboard(dashboard)
                                for dashboard in _get_published_dashboards_queryset(
                                    Dashboard.objects.filter(
                                        content_type=contentnode_ct,
                                        object_id=str(folder.id),
                                    ),
                                )
                            ],
                        }
                        for folder in section.children.filter(type="folder")
                    ],
                    "dashboards": [
                        _serialize_dashboard(dashboard)
                        for dashboard in _get_published_dashboards_queryset(
                            Dashboard.objects.filter(
                                content_type=contentnode_ct,
                                object_id=str(section.id),
                            ),
                        )
                    ],
                }
                for section in sections
            ]
        elif obj.type == "section":
            # Return folders with datasets and dashboards
            folders = obj.children.filter(type="folder").prefetch_related("datasets")
            return [
                {
                    "id": folder.id,
                    "name_en": folder.name_en,
                    "name_ar": folder.name_ar,
                    "datasets": [
                        {
                            "id": dataset.id,
                            "name_en": dataset.name_en,
                            "name_ar": dataset.name_ar,
                            "superset_dataset_id": dataset.superset_dataset_id,
                            "is_published": dataset.is_published,
                            "selected_columns": dataset.selected_columns,
                        }
                        for dataset in folder.datasets.all()
                    ],
                    "dashboards": [
                        _serialize_dashboard(dashboard)
                        for dashboard in _get_published_dashboards_queryset(
                            Dashboard.objects.filter(
                                content_type=contentnode_ct,
                                object_id=str(folder.id),
                            ),
                        )
                    ],
                }
                for folder in folders
            ]
        elif obj.type == "folder":
            # Return datasets and dashboards
            datasets = obj.datasets.all()
            dashboards = _get_published_dashboards_queryset(
                Dashboard.objects.filter(
                    content_type=contentnode_ct,
                    object_id=str(obj.id),
                ),
            )
            return {
                "datasets": [
                    {
                        "id": dataset.id,
                        "name_en": dataset.name_en,
                        "name_ar": dataset.name_ar,
                        "superset_dataset_id": dataset.superset_dataset_id,
                        "is_published": dataset.is_published,
                        "selected_columns": dataset.selected_columns,
                    }
                    for dataset in datasets
                ],
                "dashboards": [
                    _serialize_dashboard(dashboard) for dashboard in dashboards
                ],
            }
        return None


class ContentNodeCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating content nodes."""

    class Meta:
        """Meta options."""

        model = ContentNode
        fields = [
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "type",
            "parent",
            "metadata",
            "id",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["type", "id", "created_at", "updated_at"]

    def _validate_topic(
        self: "ContentNodeCreateSerializer",
        parent: ContentNode | None,
    ) -> None:
        """Validate topic constraints.

        Args:
            parent: The parent node.

        Raises:
            serializers.ValidationError: If topics have a parent.
        """
        if parent:
            raise serializers.ValidationError(
                {"parent": [_("Topics cannot have a parent.")]},
            )

    def _validate_section(
        self: "ContentNodeCreateSerializer",
        parent: ContentNode | None,
        parent_in_attrs: bool,
    ) -> None:
        """Validate section constraints.

        Args:
            parent: The parent node.
            parent_in_attrs: Whether parent was explicitly provided in request data.

        Raises:
            serializers.ValidationError: If sections have invalid parent.
        """
        # Only validate parent if it was explicitly provided
        # (parent may be set later by perform_create in nested routes)
        if parent_in_attrs:
            if not parent:
                raise serializers.ValidationError(
                    {"parent": [_("Sections must have a topic parent.")]},
                )
            if parent.type != "topic":
                raise serializers.ValidationError(
                    {"parent": [_("Sections can only belong to topics.")]},
                )
            # Validate that parent topic is published
            if not parent.is_published:
                raise serializers.ValidationError(
                    {
                        "parent": [
                            _(
                                "Cannot create a section under an unpublished topic. "
                                "The parent topic must be published first.",
                            ),
                        ],
                    },
                )

    def _validate_folder(
        self: "ContentNodeCreateSerializer",
        parent: ContentNode | None,
        parent_in_attrs: bool,
    ) -> None:
        """Validate folder constraints.

        Args:
            parent: The parent node.
            parent_in_attrs: Whether parent was explicitly provided in request data.

        Raises:
            serializers.ValidationError: If folders have invalid parent.
        """
        # Only validate parent if it was explicitly provided
        # (parent may be set later by perform_create in nested routes)
        if parent_in_attrs:
            if not parent:
                raise serializers.ValidationError(
                    {"parent": [_("Folders must have a section parent.")]},
                )
            if parent.type != "section":
                raise serializers.ValidationError(
                    {"parent": [_("Folders can only belong to sections.")]},
                )
            # Validate that parent section is published
            if not parent.is_published:
                raise serializers.ValidationError(
                    {
                        "parent": [
                            _(
                                "Cannot create a folder under an unpublished section. "
                                "The parent section must be published first.",
                            ),
                        ],
                    },
                )

    def _get_all_version_ids(
        self: "ContentNodeCreateSerializer",
        instance: ContentNode,
    ) -> set[str]:
        """Get all version IDs in the version chain (previous and next versions).

        Args:
            instance: The ContentNode instance to get version chain for.

        Returns:
            Set of all version IDs including the instance itself.
        """
        version_ids = {instance.id}
        visited = {instance.id}

        # Collect all previous versions (going backwards in the chain to find root)
        current = instance
        while current.previous_version and current.previous_version.id not in visited:
            current = current.previous_version
            version_ids.add(current.id)
            visited.add(current.id)

        # Now traverse forwards from the root to collect all next versions
        # Find the root (oldest version) by going to the first version without previous_version
        root = instance
        while root.previous_version:
            root = root.previous_version

        # Collect all next versions from root (breadth-first to avoid infinite loops)
        to_process = [root]
        while to_process:
            current = to_process.pop(0)
            next_versions = current.next_versions.all()
            for next_version in next_versions:
                if next_version.id not in visited:
                    version_ids.add(next_version.id)
                    visited.add(next_version.id)
                    to_process.append(next_version)

        return version_ids

    def _validate_name_uniqueness(
        self: "ContentNodeCreateSerializer",
        node_type: str,
        name_en: str | None,
        name_ar: str | None,
        attrs: dict,
    ) -> None:
        """Validate that names are unique within the same node type.

        Only validates on creation. For updates, only validates if the name is actually changing.
        Excludes archived nodes and all versions of the same ContentNode from uniqueness checks.

        Args:
            node_type: The type of the node (topic, section, or folder).
            name_en: The English name to validate.
            name_ar: The Arabic name to validate.
            attrs: The attributes being validated (to check if names are changing).

        Raises:
            serializers.ValidationError: If a node with the same type and name already exists.
        """
        # Determine the source instance for version-chain checks:
        # - For normal updates: the serializer instance
        # - For new versions (created via workflow): context["version_source"]
        source_instance = self.instance or self.context.get("version_source")

        # Only validate uniqueness on creation, or on updates when the name is changing
        if source_instance:
            name_en_changed = (
                attrs.get("name_en") is not None
                and attrs.get("name_en") != source_instance.name_en
            )
            name_ar_changed = (
                attrs.get("name_ar") is not None
                and attrs.get("name_ar") != source_instance.name_ar
            )

            # If neither name is changing, skip validation
            if not name_en_changed and not name_ar_changed:
                return

            # Only check uniqueness for the names that are actually changing
            if not name_en_changed:
                name_en = None
            if not name_ar_changed:
                name_ar = None

        # Build base queryset for the same type, excluding archived nodes
        queryset = ContentNode.objects.filter(type=node_type, is_archived=False)

        # Exclude all versions of the same ContentNode (if we have a source instance)
        if source_instance:
            version_ids = self._get_all_version_ids(source_instance)
            queryset = queryset.exclude(pk__in=version_ids)

        # Check English name uniqueness (only if name_en is provided and not None)
        if name_en and queryset.filter(name_en=name_en).exists():
            raise serializers.ValidationError(
                {
                    "name_en": [
                        _("A %(node_type)s with this English name already exists.")
                        % {"node_type": node_type},
                    ],
                },
            )

        # Check Arabic name uniqueness (only if name_ar is provided and not None)
        if name_ar and queryset.filter(name_ar=name_ar).exists():
            raise serializers.ValidationError(
                {
                    "name_ar": [
                        _("A %(node_type)s with this Arabic name already exists.")
                        % {"node_type": node_type},
                    ],
                },
            )

    def _get_effective_values(
        self: "ContentNodeCreateSerializer",
        attrs: dict,
    ) -> tuple[str | None, str | None, str | None]:
        """Get effective values for validation, considering partial updates.

        Args:
            attrs: The attributes being validated.

        Returns:
            Tuple of (node_type, name_en, name_ar) with defaults from instance if updating.
        """
        # Get type from context (set by view) or from instance (if updating)
        node_type = self.context.get("node_type")
        if self.instance:
            node_type = self.instance.type

        name_en = attrs.get("name_en")
        name_ar = attrs.get("name_ar")

        # For partial updates, use existing values if not in attrs
        if self.instance:
            name_en = name_en or self.instance.name_en
            name_ar = name_ar or self.instance.name_ar

        return node_type, name_en, name_ar

    def _validate_hierarchy_by_type(
        self: "ContentNodeCreateSerializer",
        node_type: str,
        parent: ContentNode | None,
        parent_in_attrs: bool,
    ) -> None:
        """Validate hierarchy constraints based on node type.

        Args:
            node_type: The type of node being created/updated.
            parent: The parent node.
            parent_in_attrs: Whether parent was explicitly provided in request data.
        """
        if node_type == "topic":
            self._validate_topic(parent)
        elif node_type == "section":
            self._validate_section(parent, parent_in_attrs)
        elif node_type == "folder":
            self._validate_folder(parent, parent_in_attrs)

    def validate(self: "ContentNodeCreateSerializer", attrs: dict) -> dict:
        """Validate hierarchy constraints, type immutability, and name uniqueness.

        Args:
            attrs: The attributes to validate.

        Returns:
            The validated attributes.
        """
        parent = attrs.get("parent")
        parent_in_attrs = "parent" in attrs

        # Get context type for immutability check (before _get_effective_values overrides it)
        context_type = self.context.get("node_type")

        # Get effective values (uses instance type when updating)
        node_type, name_en, name_ar = self._get_effective_values(attrs)

        # Validate type immutability (cannot change type after creation)
        # Check if context type (from endpoint) differs from instance type
        if self.instance and context_type and context_type != self.instance.type:
            raise serializers.ValidationError(
                {"type": [_("Cannot change the type of an existing content node.")]},
            )
        # Validate hierarchy constraints based on node type
        if node_type:
            self._validate_hierarchy_by_type(node_type, parent, parent_in_attrs)
        # Validate name uniqueness per type
        # Only validate on creation, or on update if names are actually changing
        should_validate_uniqueness = node_type and (
            not self.instance
            or attrs.get("name_en") is not None
            or attrs.get("name_ar") is not None
        )
        if should_validate_uniqueness:
            self._validate_name_uniqueness(node_type, name_en, name_ar, attrs)
        return attrs

    def create(
        self: "ContentNodeCreateSerializer",
        validated_data: dict,
    ) -> ContentNode:
        """Create a ContentNode and attach creator/version defaults."""
        request = self.context.get("request")
        if request and hasattr(request, "user") and request.user.is_authenticated:
            validated_data["created_by"] = request.user
        return super().create(validated_data)


class TopicMetadataSerializer(serializers.ModelSerializer):
    """Serializer for topic metadata."""

    class Meta:
        """Meta options."""

        model = TopicMetadata
        fields = [
            "id",
            "node",
            "icon",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "node", "created_at", "updated_at"]

    def validate_icon(
        self: "TopicMetadataSerializer",
        value: str,
    ) -> str:
        """Validate the icon name.

        Icon name should be a valid Lucide icon name.
        """
        # Strip whitespace first
        value = value.strip() if value else value

        if not value:
            raise serializers.ValidationError([_("Icon name is required.")])

        # Basic validation: icon name should be alphanumeric with hyphens/underscores
        # This matches Lucide icon naming convention
        if not re.match(r"^[a-z0-9_-]+$", value.lower()):
            raise serializers.ValidationError(
                [
                    _(
                        "Icon name must contain only lowercase letters, numbers, hyphens, and underscores.",
                    ),
                ],
            )

        if len(value) > 100:
            raise serializers.ValidationError(
                [_("Icon name must be 100 characters or less.")],
            )

        return value

    def validate(self: "TopicMetadataSerializer", attrs: dict) -> dict:
        """Validate that the node is a topic and doesn't already have metadata.

        Args:
            attrs: The attributes to validate.

        Returns:
            The validated attributes.
        """
        # Get the node from instance (update) or context (create)
        node = self.instance.node if self.instance else self.context.get("node")

        # Validate node type
        if node and node.type != "topic":
            raise serializers.ValidationError(
                {"node": [_("Metadata can only be created for topic nodes.")]},
            )

        # Validate uniqueness: check if metadata already exists for this topic
        if (
            not self.instance
            and node
            and TopicMetadata.objects.filter(node=node).exists()
        ):
            raise serializers.ValidationError(
                {"node": [_("Metadata already exists for this topic.")]},
            )

        return attrs


class SectionMetadataSerializer(serializers.ModelSerializer):
    """Serializer for section metadata."""

    class Meta:
        """Meta options."""

        model = SectionMetadata
        fields = [
            "id",
            "node",
            "section_role",
            "icon",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "node", "created_at", "updated_at"]

    def validate_icon(
        self: "SectionMetadataSerializer",
        value: str,
    ) -> str:
        """Validate the icon name.

        Icon name should be a valid Lucide icon name.
        """
        # Strip whitespace first
        value = value.strip() if value else value

        if not value:
            raise serializers.ValidationError([_("Icon name is required.")])

        # Basic validation: icon name should be alphanumeric with hyphens/underscores
        # This matches Lucide icon naming convention
        if not re.match(r"^[a-z0-9_-]+$", value.lower()):
            raise serializers.ValidationError(
                [
                    _(
                        "Icon name must contain only lowercase letters, numbers, hyphens, and underscores.",
                    ),
                ],
            )

        if len(value) > 100:
            raise serializers.ValidationError(
                [_("Icon name must be 100 characters or less.")],
            )

        return value

    def validate(self: "SectionMetadataSerializer", attrs: dict) -> dict:
        """Validate that the node is a section and doesn't already have metadata.

        Args:
            attrs: The attributes to validate.

        Returns:
            The validated attributes.
        """
        # Get the node from instance (update) or context (create)
        node = self.instance.node if self.instance else self.context.get("node")

        # Validate node type
        if node and node.type != "section":
            raise serializers.ValidationError(
                {"node": [_("Metadata can only be created for section nodes.")]},
            )

        # Validate uniqueness: check if metadata already exists for this section
        if (
            not self.instance
            and node
            and SectionMetadata.objects.filter(node=node).exists()
        ):
            raise serializers.ValidationError(
                {"node": [_("Metadata already exists for this section.")]},
            )

        section_role = attrs.get("section_role")
        if self.instance and section_role is None:
            section_role = self.instance.section_role
        if section_role == SectionRole.MINISTRY_PLANNING_INDICATORS:
            qs = SectionMetadata.objects.filter(
                section_role=SectionRole.MINISTRY_PLANNING_INDICATORS,
            )
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {
                        "section_role": [
                            _(
                                "Only one Ministry Planning Indicators section "
                                "is allowed in the system.",
                            ),
                        ],
                    },
                )

        return attrs


def _sync_table_metadata_related_concepts(
    instance: TableMetadata,
    rows: list[dict],
) -> None:
    """Replace related concept rows for a table metadata instance."""
    instance.related_concepts.all().delete()
    for idx, row in enumerate(rows):
        TableMetadataRelatedConcept.objects.create(
            table_metadata=instance,
            term_ar=row.get("term_ar") or "",
            definition_ar=row.get("definition_ar") or "",
            term_en=row.get("term_en") or "",
            definition_en=row.get("definition_en") or "",
            sort_order=row.get("sort_order", idx),
        )


class TableMetadataRelatedConceptSerializer(serializers.ModelSerializer):
    """Serializer for related concept rows on table metadata."""

    class Meta:
        """Meta options."""

        model = TableMetadataRelatedConcept
        fields = [
            "id",
            "term_ar",
            "definition_ar",
            "term_en",
            "definition_en",
            "sort_order",
        ]
        read_only_fields = ["id"]


TABLE_METADATA_FIELDS = [
    "id",
    "table_name_ar",
    "table_name_en",
    "table_definition_ar",
    "table_definition_en",
    "data_collecting_org_ar",
    "data_collecting_org_en",
    "indicator_calculating_org_ar",
    "indicator_calculating_org_en",
    "indicator_publishing_org_ar",
    "indicator_publishing_org_en",
    "search_keywords_ar",
    "search_keywords_en",
    "table_objectives_ar",
    "table_objectives_en",
    "table_properties_ar",
    "table_properties_en",
    "methodology_name_ar",
    "methodology_name_en",
    "indicator_calculation_method_ar",
    "indicator_calculation_method_en",
    "periodicity_ar",
    "periodicity_en",
    "data_source_type_ar",
    "data_source_type_en",
    "data_source_name_ar",
    "data_source_name_en",
    "subject_name_ar",
    "subject_name_en",
    "base_year_ar",
    "base_year_en",
    "classifications_used_ar",
    "classifications_used_en",
    "contact_person_ar",
    "contact_person_en",
    "margin_of_error_ar",
    "margin_of_error_en",
    "notes_ar",
    "notes_en",
    "created_at",
    "updated_at",
]


class TableMetadataSerializer(serializers.ModelSerializer):
    """Full serializer for table metadata: one folder (ContentNode) + nested concepts."""

    folder = serializers.PrimaryKeyRelatedField(
        queryset=ContentNode.objects.filter(type="folder"),
        required=False,
    )
    related_concepts = TableMetadataRelatedConceptSerializer(
        many=True,
        required=False,
        allow_empty=True,
    )

    class Meta:
        """Meta options."""

        model = TableMetadata
        fields = TABLE_METADATA_FIELDS + ["folder", "related_concepts"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self: "TableMetadataSerializer", attrs: dict) -> dict:
        """Require folder on create; enforce at most one metadata row per folder."""
        folder = attrs.get("folder")
        if not self.instance and folder is None:
            raise serializers.ValidationError(
                {"folder": [_("This field is required.")]},
            )
        effective_folder = folder
        if self.instance and folder is None:
            effective_folder = self.instance.folder
        if effective_folder is not None:
            qs = TableMetadata.objects.filter(folder=effective_folder)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {"folder": [_("Table metadata already exists for this folder.")]},
                )
        return attrs

    def create(self: "TableMetadataSerializer", validated_data: dict) -> TableMetadata:
        """Create table metadata and nested rows."""
        concepts = validated_data.pop("related_concepts", []) or []
        instance = TableMetadata.objects.create(**validated_data)
        _sync_table_metadata_related_concepts(instance, concepts)
        return instance

    def update(
        self: "TableMetadataSerializer",
        instance: TableMetadata,
        validated_data: dict,
    ) -> TableMetadata:
        """Update table metadata; replace related concepts when provided."""
        concepts = validated_data.pop("related_concepts", serializers.empty)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        if concepts is not serializers.empty:
            _sync_table_metadata_related_concepts(instance, concepts or [])
        return instance


class ContentTreeSerializer(serializers.ModelSerializer):
    """Serializer for nested content hierarchy."""

    sections = serializers.SerializerMethodField()
    metadata = serializers.SerializerMethodField()
    dashboards = serializers.SerializerMethodField()

    def get_metadata(
        self: "ContentTreeSerializer",
        obj: ContentNode,
    ) -> dict | None:
        """Get metadata based on node type (topic or section)."""
        if obj.type == "topic" and hasattr(obj, "topic_meta"):
            return TopicMetadataListSerializer(obj.topic_meta).data
        elif obj.type == "section" and hasattr(obj, "section_meta"):
            return SectionMetadataListSerializer(obj.section_meta).data
        return None

    def get_dashboards(
        self: "ContentTreeSerializer",
        obj: ContentNode,
    ) -> list:
        """Get dashboards associated with this node (for topics)."""
        from superset_integration.models import Dashboard

        # Only return dashboards for topics
        if obj.type != "topic":
            return []

        # Get ContentType for ContentNode to query dashboards
        contentnode_ct = ContentType.objects.get_for_model(ContentNode)

        dashboards = _get_published_dashboards_queryset(
            Dashboard.objects.filter(
                content_type=contentnode_ct,
                object_id=str(obj.id),
            ),
        )

        return [_serialize_dashboard(dashboard) for dashboard in dashboards]

    class Meta:
        """Meta options."""

        model = ContentNode
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "sections",
            "metadata",
            "dashboards",
        ]

    def get_sections(self: "ContentTreeSerializer", obj: ContentNode) -> list:
        """Get nested sections with their folders, datasets, dashboards, and metadata."""
        from superset_integration.models import Dashboard, Dataset

        # Only include latest published section versions for this topic
        sections_qs = ContentNode.objects.filter(
            parent=obj,
            type="section",
            is_archived=False,
        )
        sections = get_latest_published_versions(
            ContentNode,
            sections_qs,
        ).prefetch_related(
            "children__datasets",
            "section_meta",
        )

        # Get ContentType for ContentNode to query dashboards
        contentnode_ct = ContentType.objects.get_for_model(ContentNode)

        return [
            {
                "id": section.id,
                "name_en": section.name_en,
                "name_ar": section.name_ar,
                "description_en": section.description_en,
                "description_ar": section.description_ar,
                "metadata": (
                    SectionMetadataListSerializer(section.section_meta).data
                    if hasattr(section, "section_meta")
                    else None
                ),
                "folders": [
                    {
                        "id": folder.id,
                        "name_en": folder.name_en,
                        "name_ar": folder.name_ar,
                        "datasets": [
                            {
                                "id": dataset.id,
                                "name_en": dataset.name_en,
                                "name_ar": dataset.name_ar,
                                "superset_dataset_id": dataset.superset_dataset_id,
                                "is_published": dataset.is_published,
                            }
                            for dataset in get_latest_published_versions(
                                Dataset,
                                folder.datasets.all(),
                            )
                        ],
                        "dashboards": [
                            _serialize_dashboard(dashboard)
                            for dashboard in _get_published_dashboards_queryset(
                                Dashboard.objects.filter(
                                    content_type=contentnode_ct,
                                    object_id=str(folder.id),
                                ),
                            )
                        ],
                    }
                    # Only include latest published folder versions under each section
                    for folder in get_latest_published_versions(
                        ContentNode,
                        ContentNode.objects.filter(
                            parent=section,
                            type="folder",
                            is_archived=False,
                        ),
                    )
                ],
                "dashboards": [
                    _serialize_dashboard(dashboard)
                    for dashboard in _get_published_dashboards_queryset(
                        Dashboard.objects.filter(
                            content_type=contentnode_ct,
                            object_id=str(section.id),
                        ),
                    )
                ],
            }
            for section in sections
        ]


class ContentTreeRangeSerializer(serializers.ModelSerializer):
    """Serializer for content tree with level range filtering (from/to)."""

    sections = serializers.SerializerMethodField()
    folders = serializers.SerializerMethodField()
    datasets = serializers.SerializerMethodField()
    metadata = serializers.SerializerMethodField()
    dashboards = serializers.SerializerMethodField()
    kpis = serializers.SerializerMethodField()

    def get_metadata(
        self: "ContentTreeRangeSerializer",
        obj: ContentNode,
    ) -> dict | None:
        """Get metadata based on node type (topic or section)."""
        from_level = self.context.get("from_level", 1)
        to_level = self.context.get("to_level", 4)

        # Level 1: Topics
        if (
            obj.type == "topic"
            and 1 >= from_level
            and 1 <= to_level
            and hasattr(obj, "topic_meta")
        ):
            return TopicMetadataListSerializer(obj.topic_meta).data
        # Level 2: Sections
        if (
            obj.type == "section"
            and 2 >= from_level
            and 2 <= to_level
            and hasattr(obj, "section_meta")
        ):
            return SectionMetadataListSerializer(obj.section_meta).data
        return None

    def get_dashboards(
        self: "ContentTreeRangeSerializer",
        obj: ContentNode,
    ) -> list:
        """Get dashboards associated with this node (for topics, sections, and folders)."""
        from superset_integration.models import Dashboard

        from_level = self.context.get("from_level", 1)
        to_level = self.context.get("to_level", 4)

        contentnode_ct = ContentType.objects.get_for_model(ContentNode)

        # Topics (level 1)
        if obj.type == "topic" and 1 >= from_level and 1 <= to_level:
            dashboards = _get_published_dashboards_queryset(
                Dashboard.objects.filter(
                    content_type=contentnode_ct,
                    object_id=str(obj.id),
                ),
            )
            return [_serialize_dashboard(dashboard) for dashboard in dashboards]

        # Sections (level 2)
        if obj.type == "section" and 2 >= from_level and 2 <= to_level:
            dashboards = _get_published_dashboards_queryset(
                Dashboard.objects.filter(
                    content_type=contentnode_ct,
                    object_id=str(obj.id),
                ),
            )
            return [_serialize_dashboard(dashboard) for dashboard in dashboards]

        # Folders (level 3)
        if obj.type == "folder" and 3 >= from_level and 3 <= to_level:
            dashboards = _get_published_dashboards_queryset(
                Dashboard.objects.filter(
                    content_type=contentnode_ct,
                    object_id=str(obj.id),
                ),
            )
            return [_serialize_dashboard(dashboard) for dashboard in dashboards]

        return []

    def get_kpis(
        self: "ContentTreeRangeSerializer",
        obj: ContentNode,
    ) -> list:
        """Get KPIs associated with this node (for topics and sections)."""
        from kpi.models import KPIPlacement

        from_level = self.context.get("from_level", 1)
        to_level = self.context.get("to_level", 4)

        # KPIs are only on topics (level 1) and sections (level 2)
        contentnode_ct = ContentType.objects.get_for_model(ContentNode)

        # Topics (level 1)
        if obj.type == "topic" and 1 >= from_level and 1 <= to_level:
            from kpi.models import KPI
            from workflow.utils import get_latest_published_versions

            # Get only published KPIs
            published_kpis = get_latest_published_versions(KPI)
            published_kpi_ids = list(published_kpis.values_list("id", flat=True))

            placements = KPIPlacement.objects.filter(
                content_type=contentnode_ct,
                object_id=str(obj.id),
                kpi_id__in=published_kpi_ids,
            ).select_related("kpi")

            return [
                {
                    "id": placement.kpi.id,
                    "name_en": placement.kpi.name_en,
                    "name_ar": placement.kpi.name_ar,
                    "description_en": placement.kpi.description_en,
                    "description_ar": placement.kpi.description_ar,
                    "superset_chart_id": placement.kpi.superset_chart_id,
                    "refresh_period": placement.kpi.refresh_period,
                    "positive_change_color": placement.kpi.positive_change_color,
                    "negative_change_color": placement.kpi.negative_change_color,
                    "current_value": (
                        str(placement.kpi.current_value)
                        if placement.kpi.current_value is not None
                        else None
                    ),
                    "previous_value": (
                        str(placement.kpi.previous_value)
                        if placement.kpi.previous_value is not None
                        else None
                    ),
                    "icon": placement.kpi.icon,
                    "unit_en": placement.kpi.unit_en,
                    "unit_ar": placement.kpi.unit_ar,
                }
                for placement in placements
            ]

        # Sections (level 2)
        if obj.type == "section" and 2 >= from_level and 2 <= to_level:
            from kpi.models import KPI
            from workflow.utils import get_latest_published_versions

            # Get only published KPIs
            published_kpis = get_latest_published_versions(KPI)
            published_kpi_ids = list(published_kpis.values_list("id", flat=True))

            placements = KPIPlacement.objects.filter(
                content_type=contentnode_ct,
                object_id=str(obj.id),
                kpi_id__in=published_kpi_ids,
            ).select_related("kpi")

            return [
                {
                    "id": placement.kpi.id,
                    "name_en": placement.kpi.name_en,
                    "name_ar": placement.kpi.name_ar,
                    "description_en": placement.kpi.description_en,
                    "description_ar": placement.kpi.description_ar,
                    "superset_chart_id": placement.kpi.superset_chart_id,
                    "refresh_period": placement.kpi.refresh_period,
                    "positive_change_color": placement.kpi.positive_change_color,
                    "negative_change_color": placement.kpi.negative_change_color,
                    "current_value": (
                        str(placement.kpi.current_value)
                        if placement.kpi.current_value is not None
                        else None
                    ),
                    "previous_value": (
                        str(placement.kpi.previous_value)
                        if placement.kpi.previous_value is not None
                        else None
                    ),
                    "icon": placement.kpi.icon,
                    "unit_en": placement.kpi.unit_en,
                    "unit_ar": placement.kpi.unit_ar,
                }
                for placement in placements
            ]

        return []

    class Meta:
        """Meta options."""

        model = ContentNode
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "sections",
            "folders",
            "datasets",
            "metadata",
            "dashboards",
            "kpis",
        ]

    def get_sections(self: "ContentTreeRangeSerializer", obj: ContentNode) -> list:
        """Get nested children based on node type and level range.

        - For topics: returns sections (level 2)
        - For sections: returns folders (level 3)
        - For folders: returns empty (datasets are handled separately)
        """
        from_level = self.context.get("from_level", 1)
        to_level = self.context.get("to_level", 4)

        contentnode_ct = ContentType.objects.get_for_model(ContentNode)

        # Handle topics: return sections (level 2)
        if obj.type == "topic":
            # If level 2 (sections) is not in range, return empty
            if 2 < from_level or 2 > to_level:
                return []

            # Only include latest published section versions for this topic
            sections_qs = ContentNode.objects.filter(
                parent=obj,
                type="section",
                is_archived=False,
            )
            sections = get_latest_published_versions(
                ContentNode,
                sections_qs,
            ).prefetch_related(
                "children__datasets",
                "section_meta",
            )

            return [
                {
                    "id": section.id,
                    "name_en": section.name_en,
                    "name_ar": section.name_ar,
                    "description_en": section.description_en,
                    "description_ar": section.description_ar,
                    "metadata": (
                        SectionMetadataListSerializer(section.section_meta).data
                        if hasattr(section, "section_meta")
                        else None
                    ),
                    "folders": (
                        self._get_folders(section, contentnode_ct)
                        if 3 >= from_level and 3 <= to_level
                        else []
                    ),
                    "dashboards": (
                        self._get_section_dashboards(section, contentnode_ct)
                        if 2 >= from_level and 2 <= to_level
                        else []
                    ),
                    "kpis": (
                        self._get_section_kpis(section, contentnode_ct)
                        if 2 >= from_level and 2 <= to_level
                        else []
                    ),
                }
                for section in sections
            ]

        # Handle sections: return empty (folders are in separate 'folders' field)
        if obj.type == "section":
            return []

        # Handle folders: return empty (datasets are in separate 'datasets' field)
        return []

    def _get_folders(
        self: "ContentTreeRangeSerializer",
        section: ContentNode,
        contentnode_ct: ContentType,
    ) -> list:
        """Get folders with datasets and dashboards (level 3)."""
        from superset_integration.models import Dashboard

        from_level = self.context.get("from_level", 1)
        to_level = self.context.get("to_level", 4)

        # Only include latest published folder versions under each section
        folders = get_latest_published_versions(
            ContentNode,
            ContentNode.objects.filter(
                parent=section,
                type="folder",
                is_archived=False,
            ),
        )
        return [
            {
                "id": folder.id,
                "name_en": folder.name_en,
                "name_ar": folder.name_ar,
                "datasets": (
                    self._get_datasets(folder)
                    if 4 >= from_level and 4 <= to_level
                    else []
                ),
                "dashboards": [
                    _serialize_dashboard(dashboard)
                    for dashboard in _get_published_dashboards_queryset(
                        Dashboard.objects.filter(
                            content_type=contentnode_ct,
                            object_id=str(folder.id),
                        ),
                    )
                ],
            }
            for folder in folders
        ]

    def get_folders(self: "ContentTreeRangeSerializer", obj: ContentNode) -> list:
        """Get folders when serializing a section directly (level 3)."""
        from_level = self.context.get("from_level", 1)
        to_level = self.context.get("to_level", 4)

        # Only return folders if this is a section and level 3 is in range
        if obj.type == "section" and 3 >= from_level and 3 <= to_level:
            contentnode_ct = ContentType.objects.get_for_model(ContentNode)
            return self._get_folders(obj, contentnode_ct)

        # For topics, folders are nested in sections, not at top level
        # For folders, this field is not applicable
        return []

    def get_datasets(self: "ContentTreeRangeSerializer", obj: ContentNode) -> list:
        """Get datasets when serializing a folder directly (level 4)."""
        from_level = self.context.get("from_level", 1)
        to_level = self.context.get("to_level", 4)

        # Only return datasets if this is a folder and level 4 is in range
        if obj.type == "folder" and 4 >= from_level and 4 <= to_level:
            return self._get_datasets(obj)

        # For other types, datasets are nested in folders, not at top level
        return []

    def _get_datasets(self: "ContentTreeRangeSerializer", folder: ContentNode) -> list:
        """Get datasets for a folder (level 4)."""
        from superset_integration.models import Dataset

        datasets = get_latest_published_versions(Dataset, folder.datasets.all())
        return [
            {
                "id": dataset.id,
                "name_en": dataset.name_en,
                "name_ar": dataset.name_ar,
                "superset_dataset_id": dataset.superset_dataset_id,
                "is_published": dataset.is_published,
            }
            for dataset in datasets
        ]

    def _get_section_dashboards(
        self: "ContentTreeRangeSerializer",
        section: ContentNode,
        contentnode_ct: ContentType,
    ) -> list:
        """Get dashboards for a section (level 2)."""
        from superset_integration.models import Dashboard

        dashboards = _get_published_dashboards_queryset(
            Dashboard.objects.filter(
                content_type=contentnode_ct,
                object_id=str(section.id),
            ),
        )
        return [_serialize_dashboard(dashboard) for dashboard in dashboards]

    def _get_section_kpis(
        self: "ContentTreeRangeSerializer",
        section: ContentNode,
        contentnode_ct: ContentType,
    ) -> list:
        """Get KPIs for a section (level 2)."""
        from kpi.models import KPI, KPIPlacement
        from workflow.utils import get_latest_published_versions

        # Get only published KPIs
        published_kpis = get_latest_published_versions(KPI)
        published_kpi_ids = list(published_kpis.values_list("id", flat=True))

        placements = KPIPlacement.objects.filter(
            content_type=contentnode_ct,
            object_id=str(section.id),
            kpi_id__in=published_kpi_ids,
        ).select_related("kpi")

        return [
            {
                "id": placement.kpi.id,
                "name_en": placement.kpi.name_en,
                "name_ar": placement.kpi.name_ar,
                "description_en": placement.kpi.description_en,
                "description_ar": placement.kpi.description_ar,
                "superset_chart_id": placement.kpi.superset_chart_id,
                "refresh_period": placement.kpi.refresh_period,
                "positive_change_color": placement.kpi.positive_change_color,
                "negative_change_color": placement.kpi.negative_change_color,
                "current_value": (
                    str(placement.kpi.current_value)
                    if placement.kpi.current_value is not None
                    else None
                ),
                "previous_value": (
                    str(placement.kpi.previous_value)
                    if placement.kpi.previous_value is not None
                    else None
                ),
                "icon": placement.kpi.icon,
                "unit_en": placement.kpi.unit_en,
                "unit_ar": placement.kpi.unit_ar,
            }
            for placement in placements
        ]


class RegionSerializer(serializers.ModelSerializer):
    """Serializer for Region."""

    class Meta:
        """Meta options."""

        model = Region
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class DistrictSerializer(serializers.ModelSerializer):
    """Serializer for District."""

    class Meta:
        """Meta options."""

        model = District
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "governorate",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class NearestGovernorateSerializer(serializers.ModelSerializer):
    """Lightweight serializer for nearest governorates."""

    class Meta:
        """Meta options."""

        model = Governorate
        fields = [
            "id",
            "name_en",
            "name_ar",
            "code",
        ]
        read_only_fields = ["id", "name_en", "name_ar", "code"]


class GovernorateListSerializer(serializers.ModelSerializer):
    """Serializer for listing and retrieving governorates with all related data."""

    region = RegionSerializer(read_only=True)
    districts = DistrictSerializer(many=True, read_only=True)
    nearest_governorates = NearestGovernorateSerializer(
        source="nearest_governorate",
        many=True,
        read_only=True,
    )

    class Meta:
        """Meta options."""

        model = Governorate
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "code",
            "area",
            "number_of_population_in_end_of_year",
            "growth_rate_of_population",
            "region",
            "districts",
            "nearest_governorates",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class GovernorateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for updating governorate population fields (admin only)."""

    class Meta:
        """Meta options."""

        model = Governorate
        fields = [
            "number_of_population_in_end_of_year",
            "growth_rate_of_population",
        ]

    def validate_number_of_population_in_end_of_year(
        self: "GovernorateUpdateSerializer",
        value: int,
    ) -> int:
        """Validate population count is non-negative."""
        if value < 0:
            raise serializers.ValidationError(
                _("Population count must be a non-negative number."),
                code="invalid",
            )
        return value


class GovernorateSerializer(serializers.ModelSerializer):
    """Serializer for Governorate."""

    class Meta:
        """Meta options."""

        model = Governorate
        fields = [
            "id",
            "name_en",
            "name_ar",
            "code",
        ]


class TopicFollowListSerializer(serializers.ModelSerializer):
    """Serializer for reading TopicFollow model."""

    topic = ContentNodeListSerializer(read_only=True)

    class Meta:
        """Meta options."""

        model = TopicFollow
        fields = ["id", "topic", "created_at"]
        read_only_fields = ["id", "topic", "created_at"]


class TopicFollowCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating TopicFollow model."""

    topic_id = serializers.CharField()

    class Meta:
        """Meta options."""

        model = TopicFollow
        fields = ["topic_id"]
        read_only_fields = []

    def validate_topic_id(self: "TopicFollowCreateSerializer", value: str) -> str:
        """Validate that topic_id exists and is a topic."""
        try:
            ContentNode.objects.get(id=value, type="topic")
        except ContentNode.DoesNotExist:
            raise serializers.ValidationError(
                _("Topic with id '%(topic_id)s' does not exist.") % {"topic_id": value},
            )
        return value

    def create(
        self: "TopicFollowCreateSerializer",
        validated_data: dict,
    ) -> TopicFollow:
        """Create a TopicFollow instance."""
        user = self.context["request"].user
        topic_id = validated_data.pop("topic_id")
        topic = ContentNode.objects.get(id=topic_id, type="topic")

        topic_follow, created = TopicFollow.objects.get_or_create(
            user=user,
            topic=topic,
        )
        if not created:
            raise serializers.ValidationError(
                _("You are already following this topic."),
            )

        return topic_follow
