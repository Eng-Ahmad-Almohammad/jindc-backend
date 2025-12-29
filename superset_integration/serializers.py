"""Serializers for superset_integration app models."""

import logging
from typing import Any, Dict, Optional

from django.contrib.contenttypes.models import ContentType
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from content.models import ContentNode, Governorate, MainPage
from superset_integration.models import Dashboard, Dataset, DatasetConfiguration

logger = logging.getLogger(__name__)


class DatasetListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing datasets."""

    node_hierarchy = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = Dataset
        fields = [
            "id",
            "superset_dataset_id",
            "name_en",
            "name_ar",
            "is_published",
            "node",
            "node_hierarchy",
            "selected_columns",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_node_hierarchy(self: "DatasetListSerializer", obj: Dataset) -> dict | None:
        """Return folder -> section -> topic as a nested object with parent recursion."""
        node = getattr(obj, "node", None)
        return _serialize_node_with_parents(node) if node else None


class DatasetDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for datasets."""

    node_hierarchy = serializers.SerializerMethodField()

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
            "selected_columns",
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

    class Meta:
        """Meta options."""

        model = Dataset
        fields = [
            "node",
            "superset_dataset_id",
            "name_en",
            "name_ar",
            "is_published",
            "selected_columns",
        ]

    def validate_node(
        self: "DatasetCreateSerializer",
        value: ContentNode,
    ) -> ContentNode:
        """Ensure the node is a folder."""
        if value.type != "folder":
            raise serializers.ValidationError(
                [_("Datasets can only be linked to folders.")],
                code="invalid",
            )
        return value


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

    superset_id = serializers.IntegerField(help_text="Superset dataset ID to publish")
    node = serializers.PrimaryKeyRelatedField(
        queryset=ContentNode.objects.filter(type="folder"),
        help_text="Content node (folder) to attach the dataset to",
    )
    name_en = serializers.CharField(allow_blank=False)
    name_ar = serializers.CharField(allow_blank=False)
    selected_columns = serializers.ListField(
        child=serializers.DictField(
            child=serializers.CharField(),
            help_text="Column mapping with 'name' (Superset column) and 'label' (admin alias)",
        ),
        allow_empty=False,
        help_text=(
            "List of column mappings. Format: "
            "[{'name': 'column_name', 'label': 'Display Name'}, ...]"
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
        """Ensure dataset is not already published."""
        superset_id = str(attrs["superset_id"])
        if Dataset.objects.filter(superset_dataset_id=superset_id).exists():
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
        help_text="Dataset ID to create configuration for",
    )
    columns = serializers.ListField(
        child=serializers.DictField(
            child=serializers.CharField(),
            help_text="Column mapping with 'name' (Superset column) and optionally 'label'",
        ),
        allow_empty=True,
        help_text=(
            "List of column mappings. Format: "
            "[{'name': 'column_name', 'label': 'Display Name'}, ...] "
            "or simple strings: ['column_name', ...]. "
            "Only the 'name' values are stored."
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
                        "Dataset must be published (is_published=True) to create a configuration.",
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

    class Meta:
        """Meta options."""

        model = Dashboard
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_dashboard_id",
            "embed_uuid",
            "is_published",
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


class DashboardDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for Dashboards."""

    entity_type = serializers.SerializerMethodField()
    entity_id = serializers.CharField(source="object_id", read_only=True)
    entity_info = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = Dashboard
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_dashboard_id",
            "embed_uuid",
            "is_published",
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


class DashboardCreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating Dashboards with direct entity relationship."""

    place = serializers.ChoiceField(
        choices=["main", "gov", "topic", "section", "folder"],
        help_text="Place type: 'main', 'gov', 'topic', 'section', or 'folder'",
        write_only=True,
    )
    entity_id = serializers.CharField(
        required=False,
        allow_blank=False,
        allow_null=True,
        write_only=True,
        help_text="Required if place='gov', 'topic', 'section', or 'folder'. Not required for 'main'. Entity ID",
    )

    class Meta:
        """Meta options."""

        model = Dashboard
        fields = [
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_dashboard_id",
            "is_published",
            "place",
            "entity_id",
        ]

    def validate(  # noqa: C901
        self: "DashboardCreateUpdateSerializer",
        attrs: dict,
    ) -> dict:
        """Validate place and entity_id, and enforce one-to-one relationships."""
        place = attrs.get("place")
        entity_id = attrs.get("entity_id")

        # For updates (PATCH), if place and entity_id are not provided, skip validation
        # This allows partial updates like just updating is_published
        if self.instance is not None and place is None and entity_id is None:
            # This is an update without changing place/entity_id, skip entity validation
            return attrs

        # Validate entity_id is provided for non-main places
        if place in ["gov", "topic", "section", "folder"] and not entity_id:
            raise serializers.ValidationError(
                {"entity_id": [f"Entity ID is required when place='{place}'"]},
            )

        # Get entity and content_type
        entity = None
        content_type = None

        if place == "main":
            # Get MainPage (should be only one) - no entity_id required
            entity = MainPage.objects.first()
            if not entity:
                raise serializers.ValidationError(
                    {"place": ["MainPage does not exist"]},
                )
            content_type = ContentType.objects.get_for_model(MainPage)

        elif place == "gov":
            try:
                entity = Governorate.objects.get(id=entity_id)
            except Governorate.DoesNotExist:
                raise serializers.ValidationError(
                    {"entity_id": [f"Governorate with id '{entity_id}' not found"]},
                )
            content_type = ContentType.objects.get_for_model(Governorate)

        elif place in ["topic", "section", "folder"]:
            try:
                entity = ContentNode.objects.get(id=entity_id)
                # Verify type matches
                if place == "topic" and entity.type != "topic":
                    raise serializers.ValidationError(
                        {
                            "entity_id": [
                                f"ContentNode with id '{entity_id}' is not a topic",
                            ],
                        },
                    )
                if place == "section" and entity.type != "section":
                    raise serializers.ValidationError(
                        {
                            "entity_id": [
                                f"ContentNode with id '{entity_id}' is not a section",
                            ],
                        },
                    )
                if place == "folder" and entity.type != "folder":
                    raise serializers.ValidationError(
                        {
                            "entity_id": [
                                f"ContentNode with id '{entity_id}' is not a folder",
                            ],
                        },
                    )
            except ContentNode.DoesNotExist:
                raise serializers.ValidationError(
                    {"entity_id": [f"ContentNode with id '{entity_id}' not found"]},
                )
            content_type = ContentType.objects.get_for_model(ContentNode)

        # Store entity info in attrs for use in create/update
        attrs["_entity"] = entity
        attrs["_content_type"] = content_type

        # Validation: One-to-one relationship for non-folder entities
        # For main, gov, topic, section: each entity can have only one dashboard
        # For folder: many dashboards allowed per folder
        if place and place != "folder" and entity:
            # Check if entity already has a dashboard
            existing_dashboard = (
                Dashboard.objects.filter(
                    content_type=content_type,
                    object_id=str(entity.id),
                )
                .exclude(id=self.instance.id if self.instance else None)
                .first()
            )

            if existing_dashboard:
                raise serializers.ValidationError(
                    {
                        "place": [
                            f"This {place} already has a dashboard. "
                            f"Each {place} can only have one dashboard.",
                        ],
                    },
                )

        # Validation: Each dashboard (except folder) belongs to only one entity
        # For folder: dashboard can belong to one folder only (but folder can have many)
        # This is already enforced by the model structure (single content_type/object_id)

        return attrs

    def validate_superset_dashboard_id(
        self: "DashboardCreateUpdateSerializer",
        value: str,
    ) -> str:
        """Ensure the dashboard exists in Superset."""
        from .superset_client import SupersetClientManager

        try:
            # Convert string to int for Superset API call
            dashboard_id = int(value)
        except (ValueError, TypeError):
            raise serializers.ValidationError(
                ["Dashboard ID must be a valid integer."],
            )

        try:
            SupersetClientManager.get_dashboard_by_id(dashboard_id)
        except Exception as exc:  # pragma: no cover - relies on external service
            raise serializers.ValidationError(
                ["Dashboard not found in Superset"],
            ) from exc

        return value

    def create(
        self: "DashboardCreateUpdateSerializer",
        validated_data: dict,
    ) -> Dashboard:
        """Create Dashboard with direct entity relationship."""
        from .superset_client import SupersetClientManager

        # Extract entity info
        validated_data.pop("place")  # Remove place (not stored in model)
        validated_data.pop(
            "entity_id",
            None,
        )  # Remove entity_id if present (not stored in model)
        entity = validated_data.pop("_entity")
        content_type = validated_data.pop("_content_type")

        # Get dashboard details from Superset to validate it exists
        superset_dashboard_id = validated_data.get("superset_dashboard_id")
        if superset_dashboard_id:
            try:
                dashboard_id = int(superset_dashboard_id)
                SupersetClientManager.get_dashboard_by_id(dashboard_id)
            except Exception as exc:  # pragma: no cover - relies on external service
                # If we can't fetch dashboard details, continue with provided data
                logger.warning(
                    "Failed to fetch dashboard details from Superset: %s",
                    exc,
                )

        # Set entity relationship
        validated_data["content_type"] = content_type
        validated_data["object_id"] = str(entity.id)

        # Create the Dashboard
        dashboard = Dashboard.objects.create(**validated_data)

        return dashboard

    def update(
        self: "DashboardCreateUpdateSerializer",
        instance: Dashboard,
        validated_data: dict,
    ) -> Dashboard:
        """Update Dashboard - allows updating name_en, name_ar, description_en, description_ar, and is_published."""
        # Only allow updating specific fields
        allowed_fields = [
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "is_published",
        ]

        # Filter validated_data to only include allowed fields
        filtered_data = {k: v for k, v in validated_data.items() if k in allowed_fields}

        # Remove place and entity_id if they were provided (not allowed in update)
        filtered_data.pop("place", None)
        filtered_data.pop("entity_id", None)
        filtered_data.pop("_entity", None)
        filtered_data.pop("_content_type", None)

        # Update only allowed Dashboard fields
        for attr, value in filtered_data.items():
            setattr(instance, attr, value)
        instance.save()

        return instance


# ============================================================
# =============== Dashboard Serializers (from dashboards) ===
# ============================================================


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


class PublishedDashboardSerializer(serializers.ModelSerializer):
    """Serializer for Dashboard model (published dashboards)."""

    class Meta:
        """Meta options for PublishedDashboardSerializer."""

        model = Dashboard
        fields = [
            "id",
            "superset_dashboard_id",
            "embed_uuid",
            "name_en",
            "name_ar",
            "is_published",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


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
        help_text="List of charts",
    )
