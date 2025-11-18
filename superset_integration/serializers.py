"""Serializers for superset_integration app models."""

from typing import Any, Dict, Optional

from rest_framework import serializers

from content.models import ContentNode

from .models import KPI, Dataset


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


class KPIListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing KPIs."""

    node_name_en = serializers.CharField(source="node.name_en", read_only=True)
    node_name_ar = serializers.CharField(source="node.name_ar", read_only=True)

    class Meta:
        """Meta options."""

        model = KPI
        fields = [
            "id",
            "identifier",
            "name_en",
            "name_ar",
            "node",
            "node_name_en",
            "node_name_ar",
            "has_arrow",
            "superset_metric",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class KPIDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for KPIs."""

    node_name_en = serializers.CharField(source="node.name_en", read_only=True)
    node_name_ar = serializers.CharField(source="node.name_ar", read_only=True)

    class Meta:
        """Meta options."""

        model = KPI
        fields = [
            "id",
            "identifier",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "node",
            "node_name_en",
            "node_name_ar",
            "has_arrow",
            "arrow_up_color",
            "arrow_down_color",
            "superset_metric",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_node(
        self: "KPIDetailSerializer",
        value: Optional[ContentNode],
    ) -> Optional[ContentNode]:
        """Ensure the node is a topic or section."""
        if value and value.type not in ["topic", "section"]:
            raise serializers.ValidationError(
                "KPIs can only be linked to topics or sections.",
            )
        return value


class KPICreateSerializer(serializers.ModelSerializer):
    """Serializer for creating KPIs."""

    class Meta:
        """Meta options."""

        model = KPI
        fields = [
            "identifier",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "node",
            "has_arrow",
            "arrow_up_color",
            "arrow_down_color",
            "superset_metric",
        ]

    def validate_node(
        self: "KPICreateSerializer",
        value: Optional[ContentNode],
    ) -> Optional[ContentNode]:
        """Ensure the node is a topic or section."""
        if value and value.type not in ["topic", "section"]:
            raise serializers.ValidationError(
                "KPIs can only be linked to topics or sections.",
            )
        return value


class SyncResponseSerializer(serializers.Serializer):
    """Serializer for sync response."""

    status = serializers.CharField()
    datasets_synced = serializers.IntegerField()
    metrics_synced = serializers.IntegerField()
