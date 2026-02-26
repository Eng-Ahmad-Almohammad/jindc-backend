"""Serializers for superset_integration app models."""

import logging
from typing import Any, Dict, Optional

from django.contrib.contenttypes.models import ContentType
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from content.models import ContentNode
from identity.models import User
from superset_integration.models import Dashboard, Dataset, DatasetConfiguration
from workflow.models import WorkflowExecutionStatusChoices
from workflow.utils import get_latest_published_versions

logger = logging.getLogger(__name__)


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User model."""

    class Meta:
        """Meta options."""

        model = User
        fields = ["email", "full_name"]
        read_only_fields = ["id"]


class DatasetListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing datasets."""

    node_hierarchy = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    created_by = UserSerializer(read_only=True)
    shared_with_users = UserSerializer(many=True, read_only=True)

    class Meta:
        """Meta options."""

        model = Dataset
        fields = [
            "id",
            "superset_dataset_id",
            "name_en",
            "name_ar",
            "node",
            "node_hierarchy",
            "selected_columns",
            "status",
            "created_by",
            "shared_with_users",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_node_hierarchy(self: "DatasetListSerializer", obj: Dataset) -> dict | None:
        """Return folder -> section -> topic as a nested object with parent recursion."""
        node = getattr(obj, "node", None)
        return _serialize_node_with_parents(node) if node else None

    def get_status(self: "DatasetListSerializer", obj: Dataset) -> str | None:
        """Get workflow status for dataset."""
        return obj.workflow_status or WorkflowExecutionStatusChoices.DRAFT


class DatasetDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for datasets."""

    node_hierarchy = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    created_by = UserSerializer(read_only=True)
    shared_with_users = UserSerializer(many=True, read_only=True)

    class Meta:
        """Meta options."""

        model = Dataset
        fields = [
            "id",
            "node",
            "node_hierarchy",
            "superset_dataset_id",
            "name_en",
            "name_ar",
            "selected_columns",
            "status",
            "created_by",
            "shared_with_users",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_node_hierarchy(
        self: "DatasetDetailSerializer",
        obj: Dataset,
    ) -> dict | None:
        """Return folder -> section -> topic as a nested object with parent recursion."""
        node = getattr(obj, "node", None)
        return _serialize_node_with_parents(node) if node else None

    def get_status(self: "DatasetDetailSerializer", obj: Dataset) -> str | None:
        """Get workflow status for dataset."""
        return obj.workflow_status or WorkflowExecutionStatusChoices.DRAFT

    def validate_node(
        self: "DatasetDetailSerializer",
        value: ContentNode,
    ) -> ContentNode:
        """Ensure the node is a folder."""
        if value.type != "folder":
            raise serializers.ValidationError(
                [_("Datasets can only be linked to folders.")],
                code="invalid",
            )
        return value


class DatasetCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating datasets."""

    shared_with_users = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=User.objects.all(),
        required=False,
    )

    class Meta:
        """Meta options."""

        model = Dataset
        fields = [
            "node",
            "shared_with_users",
            "superset_dataset_id",
            "name_en",
            "name_ar",
            "selected_columns",
        ]

    def validate_node(
        self: "DatasetCreateSerializer",
        value: ContentNode | None,
    ) -> ContentNode | None:
        """Ensure the node is a folder and is published."""
        if value is None:
            return value
        if value.type != "folder":
            raise serializers.ValidationError(
                [_("Datasets can only be linked to folders.")],
                code="invalid",
            )
        # Validate that folder is published
        if not value.is_published:
            raise serializers.ValidationError(
                [
                    _(
                        "Cannot create a dataset under an unpublished folder. "
                        "The folder must be published first.",
                    ),
                ],
                code="invalid",
            )
        return value

    def validate(
        self: "DatasetCreateSerializer",
        attrs: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Validate dataset placement mode and selected columns."""
        self._validate_node_or_shared_users(attrs)
        self._validate_selected_columns(attrs)
        return attrs

    def _validate_node_or_shared_users(
        self: "DatasetCreateSerializer",
        attrs: Dict[str, Any],
    ) -> None:
        """Validate that dataset is either node-linked or user-shared."""
        node = attrs.get(
            "node",
            self.instance.node if self.instance else None,
        )
        shared_users_input = attrs.get("shared_with_users")
        if shared_users_input is None:
            has_shared_users = (
                self.instance.shared_with_users.exists() if self.instance else False
            )
        else:
            has_shared_users = len(list(shared_users_input)) > 0
        has_node = node is not None
        if has_node == has_shared_users:
            raise serializers.ValidationError(
                {
                    "non_field_errors": [
                        _(
                            "Dataset must be linked to exactly one mode: node or shared users.",
                        ),
                    ],
                },
                code="invalid",
            )

    def validate_superset_dataset_id(
        self: "DatasetCreateSerializer",
        value: str,
    ) -> str:
        """Ensure the dataset exists in Superset."""
        from .superset_client import SupersetClientManager

        try:
            superset_id = int(value)
        except (ValueError, TypeError):
            raise serializers.ValidationError(
                [_("Superset dataset ID must be a valid integer.")],
                code="invalid",
            )

        try:
            SupersetClientManager.get_dataset_by_id(superset_id)
        except Exception as exc:  # pragma: no cover - relies on external service
            raise serializers.ValidationError(
                [_("Dataset not found in Superset")],
                code="invalid",
            ) from exc

        return value

    def _get_available_column_names(
        self: "DatasetCreateSerializer",
        superset_id: int,
    ) -> set[str] | None:
        """Fetch dataset from Superset and extract available column names."""
        from .superset_client import SupersetClientManager

        try:
            dataset_details = SupersetClientManager.get_dataset_by_id(superset_id)
        except Exception:  # pragma: no cover - relies on external service
            # If we can't fetch dataset, skip this validation
            # The dataset existence will be validated in validate_superset_dataset_id
            return None

        available_columns = dataset_details.get("columns", [])
        return {
            col.get("column_name")
            for col in available_columns
            if col.get("column_name")
        }

    def _validate_column_structure(
        self: "DatasetCreateSerializer",
        col: dict[str, Any],
    ) -> str:
        """Validate column structure and return column name."""
        if not isinstance(col, dict):
            raise serializers.ValidationError(
                {
                    "selected_columns": [
                        _(
                            "Each selected column must be a dictionary with 'name' and optional 'label' fields.",
                        ),
                    ],
                },
                code="invalid",
            )
        column_name = col.get("name")
        if not column_name:
            raise serializers.ValidationError(
                {
                    "selected_columns": [
                        _(
                            "Each selected column must have a 'name' field specifying the Superset column name.",
                        ),
                    ],
                },
                code="invalid",
            )
        return column_name

    def _validate_selected_columns(
        self: "DatasetCreateSerializer",
        attrs: Dict[str, Any],
    ) -> None:
        """Validate that selected columns exist in the Superset dataset."""
        selected_columns = attrs.get("selected_columns")
        if not selected_columns:
            return

        superset_dataset_id = attrs.get(
            "superset_dataset_id",
            self.instance.superset_dataset_id if self.instance else None,
        )
        if not superset_dataset_id:
            # If no superset_dataset_id is provided, skip validation
            # It will be validated in validate_superset_dataset_id
            return

        try:
            superset_id = int(superset_dataset_id)
        except (ValueError, TypeError):
            # Invalid superset_dataset_id will be caught by validate_superset_dataset_id
            return

        available_column_names = self._get_available_column_names(superset_id)
        if available_column_names is None:
            return

        # Validate each selected column
        invalid_columns = []
        for col in selected_columns:
            column_name = self._validate_column_structure(col)
            if column_name not in available_column_names:
                invalid_columns.append(column_name)

        if invalid_columns:
            raise serializers.ValidationError(
                {
                    "selected_columns": [
                        _(
                            "The following columns do not exist in the Superset dataset: {columns}",
                        ).format(columns=", ".join(invalid_columns)),
                    ],
                },
                code="invalid",
            )

    def create(
        self: "DatasetCreateSerializer",
        validated_data: Dict[str, Any],
    ) -> Dataset:
        """Create dataset with creator and version defaults."""
        shared_with_users = validated_data.pop("shared_with_users", [])
        request = self.context.get("request")
        if request and getattr(request, "user", None) and request.user.is_authenticated:
            validated_data["created_by"] = request.user
        validated_data.setdefault("version_number", 1)
        validated_data.setdefault("is_archived", False)
        validated_data.setdefault("previous_version", None)
        dataset = super().create(validated_data)
        if shared_with_users:
            dataset.shared_with_users.set(shared_with_users)
        return dataset

    def update(
        self: "DatasetCreateSerializer",
        instance: Dataset,
        validated_data: Dict[str, Any],
    ) -> Dataset:
        """Update dataset and shared users relation."""
        shared_with_users = validated_data.pop("shared_with_users", None)
        dataset = super().update(instance, validated_data)
        if shared_with_users is not None:
            dataset.shared_with_users.set(shared_with_users)
        return dataset


class SupersetDatasetSerializer(serializers.Serializer):
    """Serializer for lightweight Superset dataset metadata."""

    id = serializers.IntegerField()
    table_name = serializers.CharField()


class SupersetDatasetColumnsSerializer(serializers.Serializer):
    """Serializer for Superset dataset column responses."""

    superset_id = serializers.IntegerField()
    columns = serializers.ListField(child=serializers.CharField(), allow_empty=True)


def _serialize_node_with_parents(node: ContentNode | None) -> dict | None:
    """Serialize a node and its parents recursively as an object chain.

    Shape:
    {
      "id": ...,
      "type": "folder|section|topic",
      "title_en": "...",
      "title_ar": "...",
      "parent": { ... } | null
    }
    """
    if node is None:
        return None
    return {
        "id": node.id,
        "type": node.type,
        "title_en": node.name_en,
        "title_ar": node.name_ar,
        "parent": _serialize_node_with_parents(node.parent),
    }


class PublishDatasetSerializer(serializers.Serializer):
    """Serializer for publishing a Superset dataset into the platform."""

    superset_id = serializers.IntegerField(
        help_text=_("Superset dataset ID to publish"),
    )
    node = serializers.PrimaryKeyRelatedField(
        queryset=ContentNode.objects.filter(type="folder"),
        help_text=_("Content node (folder) to attach the dataset to"),
    )
    name_en = serializers.CharField(allow_blank=False)
    name_ar = serializers.CharField(allow_blank=False)
    selected_columns = serializers.ListField(
        child=serializers.DictField(
            child=serializers.CharField(),
            help_text=_(
                "Column mapping with 'name' (Superset column) and 'label' (admin alias)",
            ),
        ),
        allow_empty=False,
        help_text=_(
            "List of column mappings. Format: "
            "[{'name': 'column_name', 'label': 'Display Name'}, ...]",
        ),
    )

    def validate_selected_columns(
        self: "PublishDatasetSerializer",
        value: list[dict[str, str]],
    ) -> list[dict[str, str]]:
        """Validate that each column mapping has 'name' and optionally 'label'."""
        for col in value:
            if not isinstance(col, dict):
                raise serializers.ValidationError(
                    [
                        _(
                            "Each column must be an object with 'name' and 'label' fields.",
                        ),
                    ],
                    code="invalid",
                )
            if "name" not in col or not col["name"]:
                raise serializers.ValidationError(
                    [_("Each column must have a 'name' field (Superset column name).")],
                    code="invalid",
                )
            # If label is not provided, use name as label
            if "label" not in col or not col.get("label"):
                col["label"] = col["name"]
        return value

    def validate_superset_id(self: "PublishDatasetSerializer", value: int) -> int:
        """Ensure the dataset exists in Superset."""
        from .superset_client import SupersetClientManager

        try:
            self._dataset_details = SupersetClientManager.get_dataset_by_id(value)
        except Exception as exc:  # pragma: no cover - relies on external service
            raise serializers.ValidationError(
                [_("Dataset not found in Superset")],
                code="invalid",
            ) from exc
        return value

    def validate(
        self: "PublishDatasetSerializer",
        attrs: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Ensure there is no published dataset with same Superset ID."""
        superset_id = str(attrs["superset_id"])
        published_datasets = get_latest_published_versions(
            Dataset,
            Dataset.objects.filter(
                superset_dataset_id=superset_id,
                is_archived=False,
            ),
        )
        if published_datasets.exists():
            raise serializers.ValidationError(
                {"superset_id": [_("Dataset already published")]},
                code="invalid",
            )
        return attrs

    @property
    def dataset_details(self: "PublishDatasetSerializer") -> Optional[Dict[str, Any]]:
        """Expose cached Superset dataset details fetched during validation."""
        return getattr(self, "_dataset_details", None)


# ============================================================
# =============== Dataset Configuration Serializers =========
# ============================================================


class DatasetConfigurationCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating dataset configurations."""

    dataset_id = serializers.PrimaryKeyRelatedField(
        queryset=Dataset.objects.all(),
        source="dataset",
        help_text=_("Dataset ID to create configuration for"),
    )
    columns = serializers.ListField(
        child=serializers.DictField(
            child=serializers.CharField(),
            help_text=_(
                "Column mapping with 'name' (Superset column) and optionally 'label'",
            ),
        ),
        allow_empty=True,
        help_text=_(
            "List of column mappings. Format: "
            "[{'name': 'column_name', 'label': 'Display Name'}, ...] "
            "or simple strings: ['column_name', ...]. "
            "Only the 'name' values are stored.",
        ),
    )

    class Meta:
        """Meta options."""

        model = DatasetConfiguration
        fields = ["dataset_id", "columns"]

    def validate_dataset_id(
        self: "DatasetConfigurationCreateSerializer",
        value: Dataset,
    ) -> Dataset:
        """Validate that the dataset exists and is published."""
        if not value.is_published:
            raise serializers.ValidationError(
                [
                    _(
                        "Dataset must be published to create a configuration.",
                    ),
                ],
                code="invalid",
            )
        return value

    def validate_columns(
        self: "DatasetConfigurationCreateSerializer",
        value: list[dict[str, str] | str],
    ) -> list[str]:
        """Validate and normalize columns to a list of column names.

        Accepts either:
        - List of objects: [{"name": "col1", "label": "Label1"}, ...]
        - List of strings: ["col1", "col2", ...]

        Returns a list of column names (strings).
        """
        if not isinstance(value, list):
            raise serializers.ValidationError(
                [_("Columns must be a list.")],
                code="invalid",
            )

        column_names = []
        for col in value:
            if isinstance(col, dict):
                # New format: {"name": "col1", "label": "Label1"}
                if "name" not in col or not col["name"]:
                    raise serializers.ValidationError(
                        [
                            _(
                                "Each column object must have a 'name' field (Superset column name).",
                            ),
                        ],
                        code="invalid",
                    )
                column_names.append(col["name"])
            elif isinstance(col, str):
                # Simple format: "col1"
                column_names.append(col)
            else:
                raise serializers.ValidationError(
                    [
                        _(
                            "Each column must be either a string or an object with 'name' field.",
                        ),
                    ],
                    code="invalid",
                )

        return column_names

    def validate(
        self: "DatasetConfigurationCreateSerializer",
        attrs: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Validate that columns are a subset of dataset's selected_columns."""
        dataset = attrs.get("dataset")
        columns = attrs.get("columns", [])

        if not dataset:
            return attrs

        # Get column names from dataset
        selected_column_names = dataset.get_column_names()

        # Check if all columns in the request are in the dataset's selected_columns
        invalid_columns = [col for col in columns if col not in selected_column_names]
        if invalid_columns:
            raise serializers.ValidationError(
                {
                    "columns": (
                        f"{_('The following columns are not in the dataset\'s selected_columns: ')} "
                        f"{', '.join(invalid_columns)}. "
                        f"{_('Available columns: ')}{', '.join(selected_column_names)}"
                    ),
                },
            )

        return attrs


class DatasetConfigurationDetailSerializer(serializers.ModelSerializer):
    """Serializer for dataset configuration details."""

    dataset_id = serializers.CharField(source="dataset.id", read_only=True)
    url = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = DatasetConfiguration
        fields = ["id", "dataset_id", "columns", "url", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_url(
        self: "DatasetConfigurationDetailSerializer",
        obj: DatasetConfiguration,
    ) -> str:
        """Return the URL for retrieving this configuration."""
        return f"/api/v1/data/{obj.id}/?limit=100&offset=0"


class DatasetWithConfigColumnsSerializer(serializers.ModelSerializer):
    """Serializer for Dataset with configuration columns instead of selected_columns."""

    node_hierarchy = serializers.SerializerMethodField()
    columns = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = Dataset
        fields = [
            "id",
            "node",
            "node_hierarchy",
            "superset_dataset_id",
            "name_en",
            "name_ar",
            "is_published",
            "columns",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_node_hierarchy(
        self: "DatasetWithConfigColumnsSerializer",
        obj: Dataset,
    ) -> dict | None:
        """Return folder -> section -> topic as a nested object with parent recursion."""
        node = getattr(obj, "node", None)
        return _serialize_node_with_parents(node) if node else None

    def get_columns(self: "DatasetWithConfigColumnsSerializer", obj: Dataset) -> list:
        """Return columns from the configuration instead of selected_columns."""
        # Get the configuration from context (set in the view)
        config = self.context.get("config")
        if config and hasattr(config, "columns"):
            return config.columns
        # Fallback to selected_columns if no config
        return obj.selected_columns or []


class SyncResponseSerializer(serializers.Serializer):
    """Serializer for sync response."""

    status = serializers.CharField()
    datasets_synced = serializers.IntegerField()
    metrics_synced = serializers.IntegerField()


# ============================================================
# =============== Dashboard Serializers ======================
# ============================================================


class DashboardListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing Dashboards."""

    entity_type = serializers.SerializerMethodField()
    entity_id = serializers.CharField(source="object_id", read_only=True)
    entity_info = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    created_by = UserSerializer(read_only=True)
    shared_with_users = UserSerializer(many=True, read_only=True)

    class Meta:
        """Meta options."""

        model = Dashboard
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_dashboard_id_en",
            "superset_dashboard_id_ar",
            "embed_uuid_en",
            "embed_uuid_ar",
            "status",
            "created_by",
            "shared_with_users",
            "entity_type",
            "entity_id",
            "entity_info",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_entity_type(self: "DashboardListSerializer", obj: Dashboard) -> str:
        """Get the type of entity this Dashboard belongs to."""
        content_type = obj.content_type
        if content_type.model == "mainpage":
            return "main"
        elif content_type.model == "governorate":
            return "gov"
        elif content_type.model == "contentnode":
            # Check if it's a topic, section, or folder
            entity = obj.entity
            if hasattr(entity, "type"):
                return entity.type  # "topic", "section", or "folder"
            return "unknown"
        return content_type.model

    def get_entity_info(self: "DashboardListSerializer", obj: Dashboard) -> dict | None:
        """Get basic information about the entity."""
        entity = obj.entity
        if entity is None:
            return None

        content_type = obj.content_type
        if content_type.model == "mainpage":
            return {
                "id": str(entity.id),
                "type": "mainpage",
            }
        elif content_type.model == "governorate":
            return {
                "id": str(entity.id),
                "code": entity.code,
                "name_en": entity.name_en,
                "name_ar": entity.name_ar,
            }
        elif content_type.model == "contentnode":
            return {
                "id": str(entity.id),
                "type": entity.type,
                "name_en": entity.name_en,
                "name_ar": entity.name_ar,
            }
        return None

    def get_status(self: "DashboardListSerializer", obj: Dashboard) -> str | None:
        """Get workflow status for dashboard."""
        return obj.workflow_status or WorkflowExecutionStatusChoices.DRAFT


class DashboardDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for Dashboards."""

    entity_type = serializers.SerializerMethodField()
    entity_id = serializers.CharField(source="object_id", read_only=True)
    entity_info = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()
    created_by = UserSerializer(read_only=True)
    shared_with_users = UserSerializer(many=True, read_only=True)

    class Meta:
        """Meta options."""

        model = Dashboard
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_dashboard_id_en",
            "superset_dashboard_id_ar",
            "embed_uuid_en",
            "embed_uuid_ar",
            "status",
            "created_by",
            "shared_with_users",
            "entity_type",
            "entity_id",
            "entity_info",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_entity_type(self: "DashboardDetailSerializer", obj: Dashboard) -> str:
        """Get the type of entity this Dashboard belongs to."""
        content_type = obj.content_type
        if content_type.model == "mainpage":
            return "main"
        elif content_type.model == "governorate":
            return "gov"
        elif content_type.model == "contentnode":
            entity = obj.entity
            if hasattr(entity, "type"):
                return entity.type
            return "unknown"
        return content_type.model

    def get_entity_info(
        self: "DashboardDetailSerializer",
        obj: Dashboard,
    ) -> dict | None:
        """Get basic information about the entity."""
        entity = obj.entity
        if entity is None:
            return None

        content_type = obj.content_type
        if content_type.model == "mainpage":
            return {
                "id": str(entity.id),
                "type": "mainpage",
            }
        elif content_type.model == "governorate":
            return {
                "id": str(entity.id),
                "code": entity.code,
                "name_en": entity.name_en,
                "name_ar": entity.name_ar,
            }
        elif content_type.model == "contentnode":
            return {
                "id": str(entity.id),
                "type": entity.type,
                "name_en": entity.name_en,
                "name_ar": entity.name_ar,
            }
        return None

    def get_status(self: "DashboardDetailSerializer", obj: Dashboard) -> str | None:
        """Get workflow status for dashboard."""
        return obj.workflow_status or WorkflowExecutionStatusChoices.DRAFT


class DashboardCreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating Dashboards with direct entity relationship."""

    entity_id = serializers.CharField(
        required=False,
        allow_blank=False,
        allow_null=False,
        write_only=True,
        help_text=_(
            "Required for create (POST) and full update (PUT). "
            "Optional for partial update (PATCH). Section ContentNode ID (ULID format)",
        ),
    )
    shared_with_users = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=User.objects.all(),
        required=False,
    )

    class Meta:
        """Meta options."""

        model = Dashboard
        fields = [
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_dashboard_id_en",
            "superset_dashboard_id_ar",
            "entity_id",
            "shared_with_users",
        ]

    def validate(
        self: "DashboardCreateUpdateSerializer",
        attrs: dict,
    ) -> dict:
        """Validate entity_id is a section and enforce one-to-one relationships."""
        entity_id = attrs.get("entity_id")
        is_create = self.instance is None
        is_partial_update = self.instance is not None and self.partial

        # For partial updates (PATCH), if entity_id is not provided, skip validation
        # This allows partial updates like just updating is_published
        if is_partial_update and entity_id is None:
            # This is a partial update without changing entity_id, skip entity validation
            return attrs

        # For create (POST) and full update (PUT), entity_id is required
        if not entity_id:
            if is_create:
                raise serializers.ValidationError(
                    {
                        "entity_id": [
                            _("Entity ID is required for creating a dashboard"),
                        ],
                    },
                )
            else:
                # PUT request without entity_id
                raise serializers.ValidationError(
                    {"entity_id": [_("Entity ID is required for full update (PUT)")]},
                )

        # Get section entity and content_type
        try:
            entity = ContentNode.objects.get(id=entity_id)
            # Verify it's a section
            if entity.type != "section":
                raise serializers.ValidationError(
                    {
                        "entity_id": [
                            _(f"ContentNode with id '{entity_id}' is not a section"),
                        ],
                    },
                )
            # Validate that section is published
            if not entity.is_published:
                raise serializers.ValidationError(
                    {
                        "entity_id": [
                            _(
                                "Cannot create a dashboard under an unpublished section. "
                                "The section must be published first.",
                            ),
                        ],
                    },
                )
        except ContentNode.DoesNotExist:
            raise serializers.ValidationError(
                {"entity_id": [_("ContentNode with id '{entity_id}' not found")]},
            )
        content_type = ContentType.objects.get_for_model(ContentNode)

        # Store entity info in attrs for use in create/update
        attrs["_entity"] = entity
        attrs["_content_type"] = content_type

        # Validation: One-to-one relationship - each section can have only one dashboard
        existing_dashboard = (
            Dashboard.objects.filter(
                content_type=content_type,
                object_id=str(entity.id),
                is_archived=False,
            )
            .exclude(id=self.instance.id if self.instance else None)
            .first()
        )

        if existing_dashboard:
            allow_entity_conflict_for_version = self.context.get(
                "allow_entity_conflict_for_version",
                False,
            )
            source_dashboard_id = self.context.get("source_dashboard_id")
            if (
                allow_entity_conflict_for_version
                and source_dashboard_id
                and str(existing_dashboard.id) == str(source_dashboard_id)
            ):
                return attrs
            raise serializers.ValidationError(
                {
                    "entity_id": [
                        _(
                            "This section already has a dashboard. "
                            "Each section can only have one dashboard.",
                        ),
                    ],
                },
            )

        return attrs

    def _validate_dashboard_id(
        self: "DashboardCreateUpdateSerializer",
        value: str | None,
        field_name: str,
    ) -> str | None:
        """Helper method to validate a dashboard ID exists in Superset."""
        if not value:
            return value

        from .superset_client import SupersetClientManager

        try:
            # Convert string to int for Superset API call
            dashboard_id = int(value)
        except (ValueError, TypeError):
            raise serializers.ValidationError(
                {field_name: [_("Dashboard ID must be a valid integer.")]},
            )

        try:
            SupersetClientManager.get_dashboard_by_id(dashboard_id)
        except Exception as exc:  # pragma: no cover - relies on external service
            raise serializers.ValidationError(
                {field_name: [_("Dashboard not found in Superset")]},
            ) from exc

        return value

    def validate_superset_dashboard_id_en(
        self: "DashboardCreateUpdateSerializer",
        value: str,
    ) -> str:
        """Ensure the English dashboard exists in Superset."""
        validated_value = self._validate_dashboard_id(value, "superset_dashboard_id_en")
        if not validated_value:
            raise serializers.ValidationError(
                {"superset_dashboard_id_en": [_("This field is required.")]},
            )

        if not self.context.get("skip_published_id_conflict_validation", False):
            published_dashboards = get_latest_published_versions(
                Dashboard,
                Dashboard.objects.filter(is_archived=False),
            ).exclude(id=self.instance.id if self.instance else None)
            if published_dashboards.filter(superset_dashboard_id_en=value).exists():
                raise serializers.ValidationError(
                    [
                        _(
                            "Another published dashboard already uses this Superset dashboard ID.",
                        ),
                    ],
                )

        return validated_value

    def validate_superset_dashboard_id_ar(
        self: "DashboardCreateUpdateSerializer",
        value: str | None,
    ) -> str | None:
        """Ensure the Arabic dashboard exists in Superset (if provided)."""
        if not value:
            return value

        validated_value = self._validate_dashboard_id(value, "superset_dashboard_id_ar")

        if validated_value and not self.context.get(
            "skip_published_id_conflict_validation",
            False,
        ):
            published_dashboards = get_latest_published_versions(
                Dashboard,
                Dashboard.objects.filter(is_archived=False),
            ).exclude(id=self.instance.id if self.instance else None)
            if published_dashboards.filter(
                superset_dashboard_id_ar=validated_value,
            ).exists():
                raise serializers.ValidationError(
                    [
                        _(
                            "Another published dashboard already uses this Superset dashboard ID.",
                        ),
                    ],
                )

        return validated_value

    def create(
        self: "DashboardCreateUpdateSerializer",
        validated_data: dict,
    ) -> Dashboard:
        """Create Dashboard with direct entity relationship."""
        # Extract entity info
        validated_data.pop(
            "entity_id",
            None,
        )  # Remove entity_id if present (not stored in model)
        shared_with_users = validated_data.pop("shared_with_users", [])
        entity = validated_data.pop("_entity")
        content_type = validated_data.pop("_content_type")

        # Dashboard IDs are validated in validate_superset_dashboard_id_en/ar methods
        # No need to re-validate here

        # Set entity relationship
        validated_data["content_type"] = content_type
        validated_data["object_id"] = str(entity.id)
        request = self.context.get("request")
        if request and getattr(request, "user", None) and request.user.is_authenticated:
            validated_data["created_by"] = request.user
        validated_data.setdefault("version_number", 1)
        validated_data.setdefault("is_archived", False)
        validated_data.setdefault("previous_version", None)

        # Create the Dashboard
        dashboard = Dashboard.objects.create(**validated_data)
        if shared_with_users:
            dashboard.shared_with_users.set(shared_with_users)

        return dashboard

    def update(
        self: "DashboardCreateUpdateSerializer",
        instance: Dashboard,
        validated_data: dict,
    ) -> Dashboard:
        """Update Dashboard mutable fields."""
        # Only allow updating specific fields
        allowed_fields = [
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_dashboard_id_en",
            "superset_dashboard_id_ar",
        ]

        # Filter validated_data to only include allowed fields
        filtered_data = {k: v for k, v in validated_data.items() if k in allowed_fields}

        # Remove place and entity_id if they were provided (not allowed in update)
        filtered_data.pop("place", None)
        filtered_data.pop("entity_id", None)
        filtered_data.pop("_entity", None)
        filtered_data.pop("_content_type", None)
        shared_with_users = validated_data.get("shared_with_users")

        # Update only allowed Dashboard fields
        for attr, value in filtered_data.items():
            setattr(instance, attr, value)
        instance.save()
        if shared_with_users is not None:
            instance.shared_with_users.set(shared_with_users)

        return instance


# ============================================================
# =============== Dashboard Serializers (from dashboards) ===
# ============================================================


class AvailableSectionSerializer(serializers.Serializer):
    """Serializer for available section entity."""

    id = serializers.CharField()
    name_en = serializers.CharField()
    name_ar = serializers.CharField()
    description_en = serializers.CharField(
        allow_null=True,
        allow_blank=True,
        required=False,
    )
    description_ar = serializers.CharField(
        allow_null=True,
        allow_blank=True,
        required=False,
    )
    available = serializers.BooleanField()


class AvailableSectionsResponseSerializer(serializers.Serializer):
    """Serializer for available sections response."""

    sections = AvailableSectionSerializer(many=True, required=False)


class SupersetDashboardSerializer(serializers.Serializer):
    """Serializer for Superset dashboard data from Superset API.

    This serializer is used for data coming FROM Superset API (external),
    not from our database. Fields like url, thumbnail_url, dashboard_title
    are part of Superset's API response and are not stored in our Dashboard model.
    """

    id = serializers.IntegerField()
    uuid = serializers.CharField(required=False, allow_null=True)
    dashboard_title = serializers.CharField()
    url = serializers.CharField(
        required=False,
        allow_null=True,
    )  # Superset returns relative URLs, not full URLs
    thumbnail_url = serializers.CharField(
        required=False,
        allow_null=True,
    )  # Superset returns relative URLs
    owners = serializers.ListField(
        child=serializers.DictField(),
        allow_empty=True,
        required=False,
    )
    created_on_delta_humanized = serializers.CharField(
        required=False,
        allow_null=True,
    )  # Human readable time
    changed_on_delta_humanized = serializers.CharField(
        required=False,
        allow_null=True,
    )  # Human readable time
    published = serializers.BooleanField(
        required=False,
    )  # Whether dashboard is published
    status = serializers.CharField(
        required=False,
        allow_null=True,
    )  # Dashboard status (published, draft, etc.)


class EmbedTokenSerializer(serializers.Serializer):
    """Serializer for embed token response."""

    token = serializers.CharField()
    expires_at = serializers.DateTimeField()
    dashboard_id = serializers.CharField()


class ChartListResponseSerializer(serializers.Serializer):
    """Serializer for chart list response with pagination."""

    page = serializers.IntegerField(help_text="Current page number")
    page_size = serializers.IntegerField(help_text="Number of results per page")
    total = serializers.IntegerField(help_text="Total number of results")
    chart_type = serializers.CharField(help_text="Chart type filter applied")
    results = serializers.ListField(
        child=serializers.DictField(),
        help_text=_("List of charts"),
    )
