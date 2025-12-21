"""Serializers for superset_integration app models."""

import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from rest_framework import serializers

from content.models import ContentNode, Governorate, MainPage

from .models import KPI, Dashboard, Dataset, DatasetConfiguration, KPIPlacement

logger = logging.getLogger(__name__)

# Cache for mock KPI values
_MOCK_VALUES_CACHE: Optional[Dict[str, str]] = None


def _load_mock_values() -> Dict[str, str]:
    """Load all mock KPI values from JSON files and cache them."""
    global _MOCK_VALUES_CACHE

    if _MOCK_VALUES_CACHE is not None:
        return _MOCK_VALUES_CACHE

    _MOCK_VALUES_CACHE = {}
    base_dir = Path(__file__).resolve().parent.parent
    mock_files = [
        "backfill/mock-values-main-page.json",
        "backfill/mock-values-governorate.json",
        "backfill/mock-values-topic.json",
        "backfill/mock-values-section.json",
    ]

    for mock_file in mock_files:
        file_path = base_dir / mock_file
        try:
            if file_path.exists():
                with open(file_path, "r", encoding="utf-8") as f:
                    values = json.load(f)
                    _MOCK_VALUES_CACHE.update(values)
        except (json.JSONDecodeError, IOError) as exc:
            logger.warning("Failed to load mock values from %s: %s", mock_file, exc)

    return _MOCK_VALUES_CACHE


def _get_mock_kpi_value(kpi_id: str) -> Optional[str]:
    """Get mock KPI value by KPI ID."""
    mock_values = _load_mock_values()
    return mock_values.get(kpi_id)


def _extract_kpi_value_from_superset(
    superset_dataset_id: str,
    column: Optional[str] = None,
) -> Optional[str]:
    """Extract KPI value from Superset dataset data.

    Fetches data from Superset and extracts the value from the specified column
    (or the first value if no column is specified) from the first row.
    Returns None if extraction fails or dataset is unavailable.
    """
    from .superset_client import SupersetClientManager

    try:
        dataset_id = int(superset_dataset_id)

        # First, get dataset details to retrieve available column names
        dataset_details = SupersetClientManager.get_dataset_by_id(dataset_id)
        columns_meta = dataset_details.get("columns") or []
        available_columns = [
            col.get("column_name")
            for col in columns_meta
            if isinstance(col, dict) and col.get("column_name")
        ]

        # If no columns available, return None
        if not available_columns:
            logger.warning(
                "No columns found for dataset %s",
                superset_dataset_id,
            )
            return None

        # Determine which column to use
        column_to_use = column
        if not column_to_use:
            # If no column specified, use the first available column
            column_to_use = available_columns[0]
        elif column_to_use not in available_columns:
            # If specified column doesn't exist, log warning and use first available
            logger.warning(
                "Column '%s' not found in dataset %s. Available columns: %s. Using first column.",
                column,
                superset_dataset_id,
                available_columns,
            )
            column_to_use = available_columns[0]

        # Now fetch data using the determined column
        data = SupersetClientManager.get_dataset_data(dataset_id, column=column_to_use)
        # Extract value from Superset response
        # Response structure: {"result": [{"data": [{"col1": value, ...}], ...}], ...}
        result = data.get("result", [])
        if result and len(result) > 0:
            query_result = result[0]
            data_rows = query_result.get("data", [])
            if data_rows and len(data_rows) > 0:
                # Get the first row
                first_row = data_rows[0]
                if first_row:
                    # Extract value from the column we used
                    value = first_row.get(column_to_use)
                    # Convert to string if not None
                    return str(value) if value is not None else None

        return None
    except Exception as exc:  # pragma: no cover - relies on external service
        logger.warning(
            "Failed to fetch KPI value from Superset for dataset %s: %s",
            superset_dataset_id,
            exc,
        )
        return None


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
            raise serializers.ValidationError("Datasets can only be linked to folders.")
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
            raise serializers.ValidationError("Datasets can only be linked to folders.")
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
        child=serializers.CharField(),
        allow_empty=False,
        help_text="List of column names to publish",
    )

    def validate_superset_id(self: "PublishDatasetSerializer", value: int) -> int:
        """Ensure the dataset exists in Superset."""
        from .superset_client import SupersetClientManager

        try:
            self._dataset_details = SupersetClientManager.get_dataset_by_id(value)
        except Exception as exc:  # pragma: no cover - relies on external service
            raise serializers.ValidationError("Dataset not found in Superset") from exc
        return value

    def validate(
        self: "PublishDatasetSerializer",
        attrs: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Ensure dataset is not already published."""
        superset_id = str(attrs["superset_id"])
        if Dataset.objects.filter(superset_dataset_id=superset_id).exists():
            raise serializers.ValidationError(
                {"superset_id": "Dataset already published"},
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
                "Dataset must be published (is_published=True) to create a configuration.",
            )
        return value

    def validate(
        self: "DatasetConfigurationCreateSerializer",
        attrs: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Validate that columns are a subset of dataset's selected_columns."""
        dataset = attrs.get("dataset")
        columns = attrs.get("columns", [])

        if not dataset:
            return attrs

        if not isinstance(columns, list):
            raise serializers.ValidationError({"columns": "Columns must be a list."})

        selected_columns = dataset.selected_columns or []
        if not isinstance(selected_columns, list):
            selected_columns = []

        # Check if all columns in the request are in the dataset's selected_columns
        invalid_columns = [col for col in columns if col not in selected_columns]
        if invalid_columns:
            raise serializers.ValidationError(
                {
                    "columns": (
                        f"The following columns are not in the dataset's selected_columns: "
                        f"{', '.join(invalid_columns)}. "
                        f"Available columns: {', '.join(selected_columns)}"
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


class KPIPlacementSerializer(serializers.ModelSerializer):
    """Serializer for KPI placement information."""

    entity_type = serializers.SerializerMethodField()
    entity_id = serializers.CharField(source="object_id", read_only=True)
    entity_info = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = KPIPlacement
        fields = [
            "id",
            "entity_type",
            "entity_id",
            "entity_info",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_entity_type(self: "KPIPlacementSerializer", obj: KPIPlacement) -> str:
        """Get the type of entity this KPI is placed on."""
        content_type = obj.content_type
        if content_type.model == "mainpage":
            return "main"
        elif content_type.model == "governorate":
            return "gov"
        elif content_type.model == "contentnode":
            # Check if it's a topic or section
            entity = obj.entity
            if hasattr(entity, "type"):
                return entity.type  # "topic" or "section"
            return "unknown"
        return content_type.model

    def get_entity_info(
        self: "KPIPlacementSerializer",
        obj: KPIPlacement,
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


class KPIListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing KPIs."""

    placements = KPIPlacementSerializer(many=True, read_only=True)
    placements_count = serializers.SerializerMethodField()
    value = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = KPI
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_dataset_id",
            "column",
            "has_arrow",
            "last_value",
            "icon",
            "value",
            "placements_count",
            "placements",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_placements_count(self: "KPIListSerializer", obj: KPI) -> int:
        """Get count of placements for this KPI."""
        return obj.placements.count()

    def get_value(self: "KPIListSerializer", obj: KPI) -> Optional[str]:
        """Fetch the current value from Superset or mock values based on IS_MOCK_KPI setting."""
        if settings.IS_MOCK_KPI:
            return _get_mock_kpi_value(str(obj.id))
        return _extract_kpi_value_from_superset(obj.superset_dataset_id, obj.column)


class KPIDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for KPIs with all placements."""

    placements = KPIPlacementSerializer(many=True, read_only=True)
    value = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = KPI
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_dataset_id",
            "column",
            "has_arrow",
            "last_value",
            "icon",
            "value",
            "placements",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_value(self: "KPIDetailSerializer", obj: KPI) -> Optional[str]:
        """Fetch the current value from Superset or mock values based on IS_MOCK_KPI setting."""
        if settings.IS_MOCK_KPI:
            return _get_mock_kpi_value(str(obj.id))
        return _extract_kpi_value_from_superset(obj.superset_dataset_id, obj.column)


class PlacementDataSerializer(serializers.Serializer):
    """Serializer for placement data within KPI creation."""

    place = serializers.ChoiceField(
        choices=["main", "gov", "topic", "section"],
        help_text="Place type: 'main', 'gov', 'topic', or 'section'",
    )
    id = serializers.CharField(
        required=False,
        allow_blank=False,
        allow_null=True,
        help_text="Required if place='gov', 'topic', or 'section'. Entity ID",
    )

    def validate(self: "PlacementDataSerializer", attrs: dict) -> dict:
        """Validate that required parameters are provided based on place type."""
        place = attrs.get("place")
        entity_id = attrs.get("id")

        if place in ["gov", "topic", "section"] and not entity_id:
            raise serializers.ValidationError(
                {"id": [f"Entity ID is required when place='{place}'"]},
            )

        return attrs


class KPICreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating KPIs with required placements (optional for PATCH)."""

    placements = PlacementDataSerializer(many=True, required=False, allow_empty=False)
    column = serializers.CharField(required=True, allow_blank=False)

    class Meta:
        """Meta options."""

        model = KPI
        fields = [
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_dataset_id",
            "column",
            "has_arrow",
            "icon",
            "placements",
        ]

    def __init__(
        self: "KPICreateUpdateSerializer",
        *args: object,
        **kwargs: object,
    ) -> None:
        """Initialize serializer and set placements as required for POST/PUT, optional for PATCH."""
        super().__init__(*args, **kwargs)
        # Get request method from context
        request = self.context.get("request")
        if request and hasattr(request, "method"):
            # For POST and PUT, placements are required
            # For PATCH, placements are optional
            if request.method in ["POST", "PUT"]:
                self.fields["placements"].required = True
                self.fields["placements"].allow_empty = False
            elif request.method == "PATCH":
                self.fields["placements"].required = False
                self.fields["placements"].allow_empty = False

    def validate_superset_dataset_id(
        self: "KPICreateUpdateSerializer",
        value: str,
    ) -> str:
        """Ensure the dataset exists in Superset."""
        from .superset_client import SupersetClientManager

        try:
            # Convert string to int for Superset API call
            dataset_id = int(value)
        except (ValueError, TypeError):
            raise serializers.ValidationError(
                ["Dataset ID must be a valid integer."],
            )

        try:
            SupersetClientManager.get_dataset_by_id(dataset_id)
        except Exception as exc:  # pragma: no cover - relies on external service
            raise serializers.ValidationError(
                ["Dataset not found in Superset"],
            ) from exc

        return value

    def validate_placements(self: "KPICreateUpdateSerializer", value: list) -> list:
        """Validate that placements array is not empty when provided."""
        request = self.context.get("request")
        if request and hasattr(request, "method"):
            # For POST and PUT, placements must be provided and not empty
            if request.method in ["POST", "PUT"] and not value:
                raise serializers.ValidationError(
                    ["At least one placement is required."],
                )
        # For PATCH, if placements are provided, they must not be empty
        elif value is not None and not value:
            raise serializers.ValidationError(
                [
                    "Placements array cannot be empty. Omit the field to keep existing placements.",
                ],
            )
        return value

    def create(
        self: "KPICreateUpdateSerializer",
        validated_data: dict,
    ) -> KPI:
        """Create KPI and its placements."""
        # Extract placements data
        placements_data = validated_data.pop("placements", [])

        # Create the KPI
        kpi = KPI.objects.create(**validated_data)

        # Create all placements
        for placement_data in placements_data:
            self._create_placement(kpi, placement_data)

        return kpi

    def update(
        self: "KPICreateUpdateSerializer",
        instance: KPI,
        validated_data: dict,
    ) -> KPI:
        """Update KPI and replace all placements if provided."""
        # Extract placements data (may be None for PATCH)
        placements_data = validated_data.pop("placements", None)

        # Update KPI fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # If placements are provided in the request, delete all existing and recreate
        if placements_data is not None:
            # Delete all existing placements
            instance.placements.all().delete()

            # Create new placements from request
            for placement_data in placements_data:
                self._create_placement(instance, placement_data)
        # If placements_data is None (PATCH without placements), keep existing placements

        return instance

    def _create_placement(  # noqa: C901
        self: "KPICreateUpdateSerializer",
        kpi: KPI,
        placement_data: dict,
    ) -> None:
        """Create a placement for the KPI."""
        place = placement_data["place"]
        entity_id = placement_data.get("id")

        entity = None
        content_type = None

        if place == "main":
            # Get MainPage (should be only one)
            entity = MainPage.objects.first()
            if not entity:
                raise serializers.ValidationError(
                    {"placements": ["MainPage does not exist"]},
                )
            content_type = ContentType.objects.get_for_model(MainPage)

        elif place == "gov":
            # Get Governorate by id
            try:
                entity = Governorate.objects.get(id=entity_id)
            except Governorate.DoesNotExist:
                raise serializers.ValidationError(
                    {"placements": [f"Governorate with id '{entity_id}' not found"]},
                )
            content_type = ContentType.objects.get_for_model(Governorate)

        elif place in ["topic", "section"]:
            # Get ContentNode by id
            try:
                entity = ContentNode.objects.get(id=entity_id)
                # Verify type matches
                if place == "topic" and entity.type != "topic":
                    raise serializers.ValidationError(
                        {
                            "placements": [
                                f"ContentNode with id '{entity_id}' is not a topic",
                            ],
                        },
                    )
                if place == "section" and entity.type != "section":
                    raise serializers.ValidationError(
                        {
                            "placements": [
                                f"ContentNode with id '{entity_id}' is not a section",
                            ],
                        },
                    )
            except ContentNode.DoesNotExist:
                raise serializers.ValidationError(
                    {"placements": [f"ContentNode with id '{entity_id}' not found"]},
                )
            content_type = ContentType.objects.get_for_model(ContentNode)

        # Check if placement already exists (to prevent duplicates within the same request)
        if KPIPlacement.objects.filter(
            kpi=kpi,
            content_type=content_type,
            object_id=str(entity.id),
        ).exists():
            raise serializers.ValidationError(
                {
                    "placements": [
                        f"This KPI is already placed on this entity ({place})",
                    ],
                },
            )

        # Create placement
        KPIPlacement.objects.create(
            kpi=kpi,
            content_type=content_type,
            object_id=str(entity.id),
        )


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
