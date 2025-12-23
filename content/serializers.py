"""Serializers for content app models."""

import re

from django.contrib.contenttypes.models import ContentType
from django.core.files.uploadedfile import InMemoryUploadedFile
from rest_framework import serializers

from utils.exceptions import FileSizeExceededError, InvalidFileTypeError
from utils.file import validate_file_by_size_and_mime_type

from .models import ContentNode, District, Governorate, Region, SectionMetadata, TopicMetadata


class TopicMetadataListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for topic metadata in list views."""

    class Meta:
        """Meta options."""

        model = TopicMetadata
        fields = [
            "id",
            "icon",
            "logo",
            "banner",
            "quality_standards_file",
        ]
        read_only_fields = ["id", "icon", "logo", "banner", "quality_standards_file"]


class SectionMetadataListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for section metadata in list views."""

    class Meta:
        """Meta options."""

        model = SectionMetadata
        fields = [
            "id",
            "methodology_en",
            "methodology_ar",
            "metadata_file",
        ]
        read_only_fields = ["id", "methodology_en", "methodology_ar", "metadata_file"]


class ContentNodeListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing content nodes."""

    children_count = serializers.SerializerMethodField()
    has_metadata = serializers.SerializerMethodField()
    topic_metadata = serializers.SerializerMethodField()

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


class ContentNodeDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for content nodes."""

    children_count = serializers.SerializerMethodField()
    folder_count = serializers.SerializerMethodField()
    dataset_count = serializers.SerializerMethodField()
    topic_metadata = serializers.SerializerMethodField()
    children_hierarchy = serializers.SerializerMethodField()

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
            "children_hierarchy",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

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
                                {
                                    "id": dashboard.id,
                                    "name_en": dashboard.name_en,
                                    "name_ar": dashboard.name_ar,
                                    "superset_dashboard_id": dashboard.superset_dashboard_id,
                                    "is_published": dashboard.is_published,
                                }
                                for dashboard in Dashboard.objects.filter(
                                    content_type=contentnode_ct,
                                    object_id=str(folder.id),
                                    is_published=True,
                                )
                            ],
                        }
                        for folder in section.children.filter(type="folder")
                    ],
                    "dashboards": [
                        {
                            "id": dashboard.id,
                            "name_en": dashboard.name_en,
                            "name_ar": dashboard.name_ar,
                            "superset_dashboard_id": dashboard.superset_dashboard_id,
                            "is_published": dashboard.is_published,
                        }
                        for dashboard in Dashboard.objects.filter(
                            content_type=contentnode_ct,
                            object_id=str(section.id),
                            is_published=True,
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
                        {
                            "id": dashboard.id,
                            "name_en": dashboard.name_en,
                            "name_ar": dashboard.name_ar,
                            "superset_dashboard_id": dashboard.superset_dashboard_id,
                            "is_published": dashboard.is_published,
                        }
                        for dashboard in Dashboard.objects.filter(
                            content_type=contentnode_ct,
                            object_id=str(folder.id),
                            is_published=True,
                        )
                    ],
                }
                for folder in folders
            ]
        elif obj.type == "folder":
            # Return datasets and dashboards
            datasets = obj.datasets.all()
            dashboards = Dashboard.objects.filter(
                content_type=contentnode_ct,
                object_id=str(obj.id),
                is_published=True,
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
                    {
                        "id": dashboard.id,
                        "name_en": dashboard.name_en,
                        "name_ar": dashboard.name_ar,
                        "superset_dashboard_id": dashboard.superset_dashboard_id,
                        "is_published": dashboard.is_published,
                    }
                    for dashboard in dashboards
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
                {"parent": ["Topics cannot have a parent."]},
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
                    {"parent": ["Sections must have a topic parent."]},
                )
            if parent.type != "topic":
                raise serializers.ValidationError(
                    {"parent": ["Sections can only belong to topics."]},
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
                    {"parent": ["Folders must have a section parent."]},
                )
            if parent.type != "section":
                raise serializers.ValidationError(
                    {"parent": ["Folders can only belong to sections."]},
                )

    def _validate_name_uniqueness(
        self: "ContentNodeCreateSerializer",
        node_type: str,
        name_en: str,
        name_ar: str,
    ) -> None:
        """Validate that names are unique within the same node type.

        Args:
            node_type: The type of the node (topic, section, or folder).
            name_en: The English name to validate.
            name_ar: The Arabic name to validate.

        Raises:
            serializers.ValidationError: If a node with the same type and name already exists.
        """
        # Build base queryset for the same type
        queryset = ContentNode.objects.filter(type=node_type)

        # Exclude current instance if updating
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)

        # Check English name uniqueness
        if queryset.filter(name_en=name_en).exists():
            raise serializers.ValidationError(
                {"name_en": [f"A {node_type} with this English name already exists."]},
            )

        # Check Arabic name uniqueness
        if queryset.filter(name_ar=name_ar).exists():
            raise serializers.ValidationError(
                {"name_ar": [f"A {node_type} with this Arabic name already exists."]},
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
                {"type": ["Cannot change the type of an existing content node."]},
            )

        # Validate hierarchy constraints based on node type
        if node_type:
            self._validate_hierarchy_by_type(node_type, parent, parent_in_attrs)

        # Validate name uniqueness per type (if any name field is being changed)
        if (attrs.get("name_en") or attrs.get("name_ar")) and node_type:
            self._validate_name_uniqueness(node_type, name_en, name_ar)

        return attrs


class TopicMetadataSerializer(serializers.ModelSerializer):
    """Serializer for topic metadata."""

    class Meta:
        """Meta options."""

        model = TopicMetadata
        fields = [
            "id",
            "node",
            "icon",
            "logo",
            "banner",
            "quality_standards_file",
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
            raise serializers.ValidationError(["Icon name is required."])

        # Basic validation: icon name should be alphanumeric with hyphens/underscores
        # This matches Lucide icon naming convention
        if not re.match(r"^[a-z0-9_-]+$", value.lower()):
            raise serializers.ValidationError(
                [
                    "Icon name must contain only lowercase letters, numbers, hyphens, and underscores.",
                ],
            )

        if len(value) > 100:
            raise serializers.ValidationError(
                ["Icon name must be 100 characters or less."],
            )

        return value

    def validate_logo(
        self: "TopicMetadataSerializer",
        value: InMemoryUploadedFile,
    ) -> InMemoryUploadedFile:
        """Validate the logo file.

        Allowed types: PNG, JPEG, JPG, SVG
        Max size: 5MB

        Warning:
            SVG files can contain JavaScript and pose XSS security risks.
            Consider sanitizing SVG uploads or serving with strict CSP headers.
        """
        try:
            validate_file_by_size_and_mime_type(
                file=value,
                max_size_mb=5,
                allowed_types=["PNG", "JPEG", "JPG", "SVG"],
            )
        except (FileSizeExceededError, InvalidFileTypeError) as e:
            raise serializers.ValidationError([str(e)])
        return value

    def validate_banner(
        self: "TopicMetadataSerializer",
        value: InMemoryUploadedFile,
    ) -> InMemoryUploadedFile:
        """Validate the banner file.

        Allowed types: PNG, JPEG, JPG, SVG
        Max size: 5MB

        Warning:
            SVG files can contain JavaScript and pose XSS security risks.
            Consider sanitizing SVG uploads or serving with strict CSP headers.
        """
        try:
            validate_file_by_size_and_mime_type(
                file=value,
                max_size_mb=5,
                allowed_types=["PNG", "JPEG", "JPG", "SVG"],
            )
        except (FileSizeExceededError, InvalidFileTypeError) as e:
            raise serializers.ValidationError([str(e)])
        return value

    def validate_quality_standards_file(
        self: "TopicMetadataSerializer",
        value: InMemoryUploadedFile,
    ) -> InMemoryUploadedFile:
        """Validate the quality standards PDF file.

        Allowed types: PDF only
        Max size: 50MB
        """
        if not value:
            return value
        try:
            validate_file_by_size_and_mime_type(
                file=value,
                max_size_mb=50,
                allowed_types=["PDF"],
            )
        except (FileSizeExceededError, InvalidFileTypeError) as e:
            raise serializers.ValidationError([str(e)])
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
                {"node": ["Metadata can only be created for topic nodes."]},
            )

        # Validate uniqueness: check if metadata already exists for this topic
        if (
            not self.instance
            and node
            and TopicMetadata.objects.filter(node=node).exists()
        ):
            raise serializers.ValidationError(
                {"node": ["Metadata already exists for this topic."]},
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
            "methodology_en",
            "methodology_ar",
            "metadata_file",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "node", "created_at", "updated_at"]

    def validate_metadata_file(
        self: "SectionMetadataSerializer",
        value: InMemoryUploadedFile,
    ) -> InMemoryUploadedFile:
        """Validate the metadata file.

        Allowed types: PDF, CSV, Excel (XLSX, XLS)
        Max size: 50MB
        """
        if not value:
            return value
        try:
            validate_file_by_size_and_mime_type(
                file=value,
                max_size_mb=50,
                allowed_types=["PDF", "CSV", "XLSX", "XLS"],
            )
        except (FileSizeExceededError, InvalidFileTypeError) as e:
            raise serializers.ValidationError([str(e)])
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
                {"node": ["Metadata can only be created for section nodes."]},
            )

        # Validate uniqueness: check if metadata already exists for this section
        if (
            not self.instance
            and node
            and SectionMetadata.objects.filter(node=node).exists()
        ):
            raise serializers.ValidationError(
                {"node": ["Metadata already exists for this section."]},
            )

        return attrs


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

        dashboards = Dashboard.objects.filter(
            content_type=contentnode_ct,
            object_id=str(obj.id),
            is_published=True,
        )

        return [
            {
                "id": dashboard.id,
                "name_en": dashboard.name_en,
                "name_ar": dashboard.name_ar,
                "superset_dashboard_id": dashboard.superset_dashboard_id,
                "is_published": dashboard.is_published,
            }
            for dashboard in dashboards
        ]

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
        from superset_integration.models import Dashboard

        sections = obj.children.filter(type="section").prefetch_related(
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
                            for dataset in folder.datasets.all()
                        ],
                        "dashboards": [
                            {
                                "id": dashboard.id,
                                "name_en": dashboard.name_en,
                                "name_ar": dashboard.name_ar,
                                "superset_dashboard_id": dashboard.superset_dashboard_id,
                                "is_published": dashboard.is_published,
                            }
                            for dashboard in Dashboard.objects.filter(
                                content_type=contentnode_ct,
                                object_id=str(folder.id),
                            )
                        ],
                    }
                    for folder in section.children.filter(type="folder")
                ],
                "dashboards": [
                    {
                        "id": dashboard.id,
                        "name_en": dashboard.name_en,
                        "name_ar": dashboard.name_ar,
                        "superset_dashboard_id": dashboard.superset_dashboard_id,
                        "is_published": dashboard.is_published,
                    }
                    for dashboard in Dashboard.objects.filter(
                        content_type=contentnode_ct,
                        object_id=str(section.id),
                    )
                ],
            }
            for section in sections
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
                "Population count must be a non-negative number.",
                code="invalid",
            )
        return value

    def validate_growth_rate_of_population(
        self: "GovernorateUpdateSerializer",
        value: float,
    ) -> float:
        """Validate growth rate is between -1 and 1."""
        if value < -1 or value > 1:
            raise serializers.ValidationError(
                "Growth rate must be between -1 and 1.",
                code="invalid_percentage",
            )
        return value
