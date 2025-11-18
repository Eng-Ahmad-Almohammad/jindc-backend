"""Serializers for the dashboards app."""

from rest_framework import serializers

from superset_integration.models import SupersetConfig

from .models import PublishedDashboard, PublishedDataset


class SupersetConfigurationSerializer(serializers.ModelSerializer):
    """Serializer for SupersetConfiguration model."""

    class Meta:
        """Meta options for SupersetConfigurationSerializer."""

        model = SupersetConfig
        fields = [
            "id",
            "name",
            "superset_url",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class PublishedDashboardSerializer(serializers.ModelSerializer):
    """Serializer for PublishedDashboard model."""

    owner_username = serializers.CharField(source="owner.username", read_only=True)

    class Meta:
        """Meta options for PublishedDashboardSerializer."""

        model = PublishedDashboard
        fields = [
            "id",
            "superset_id",
            "embed_uuid",
            "title",
            "url",
            "thumbnail_url",
            "owner_username",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class SupersetDashboardSerializer(serializers.Serializer):
    """Serializer for Superset dashboard data."""

    id = serializers.IntegerField()
    uuid = serializers.CharField()
    dashboard_title = serializers.CharField()
    url = serializers.CharField()  # Superset returns relative URLs, not full URLs
    thumbnail_url = serializers.CharField(
        allow_null=True,
    )  # Superset returns relative URLs
    owners = serializers.ListField(child=serializers.DictField(), allow_empty=True)
    created_on_delta_humanized = serializers.CharField()  # Human readable time
    changed_on_delta_humanized = serializers.CharField()  # Human readable time
    published = serializers.BooleanField()  # Whether dashboard is published
    status = serializers.CharField()  # Dashboard status (published, draft, etc.)


class PublishDashboardSerializer(serializers.Serializer):
    """Serializer for publishing a dashboard."""

    superset_id = serializers.IntegerField(help_text="Superset dashboard ID to publish")

    def validate_superset_id(self: "PublishDashboardSerializer", value: int) -> int:
        """Validate that the dashboard ID exists in Superset."""
        from .superset_client import SupersetClientManager

        try:
            SupersetClientManager.get_dashboard_by_id(value)
            return value
        except Exception:
            raise serializers.ValidationError("Dashboard not found in Superset")


class EmbedTokenSerializer(serializers.Serializer):
    """Serializer for embed token response."""

    token = serializers.CharField()
    expires_at = serializers.DateTimeField()
    dashboard_id = serializers.CharField()


class SupersetDatasetSerializer(serializers.Serializer):
    """Serializer for Superset dataset data."""

    id = serializers.IntegerField()
    table_name = serializers.CharField()
    database = serializers.DictField(allow_null=True)
    schema = serializers.CharField(allow_null=True, allow_blank=True)
    description = serializers.CharField(allow_null=True, allow_blank=True)
    owners = serializers.ListField(child=serializers.DictField(), allow_empty=True)
    kind = serializers.CharField(allow_null=True, allow_blank=True)
    sql = serializers.CharField(allow_null=True, allow_blank=True)


class DatasetColumnSerializer(serializers.Serializer):
    """Serializer for dataset column metadata."""

    id = serializers.IntegerField(required=False)
    column_name = serializers.CharField()
    type = serializers.CharField(required=False)
    verbose_name = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
    )
    is_dttm = serializers.BooleanField(required=False)
    filterable = serializers.BooleanField(required=False)
    groupby = serializers.BooleanField(required=False)
    expression = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
    )


class DatasetMetricSerializer(serializers.Serializer):
    """Serializer for dataset metric metadata."""

    id = serializers.IntegerField(required=False)
    metric_name = serializers.CharField()
    metric_type = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
    )
    expression = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
    )
    verbose_name = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
    )
    description = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
    )


class DatasetDetailsSerializer(serializers.Serializer):
    """Serializer for detailed dataset information including columns and metrics."""

    id = serializers.IntegerField()
    table_name = serializers.CharField()
    database = serializers.DictField(allow_null=True)
    schema = serializers.CharField(allow_null=True, allow_blank=True)
    description = serializers.CharField(allow_null=True, allow_blank=True)
    owners = serializers.ListField(child=serializers.DictField(), allow_empty=True)
    columns = DatasetColumnSerializer(many=True, required=False)
    metrics = DatasetMetricSerializer(many=True, required=False)
    sql = serializers.CharField(allow_null=True, allow_blank=True, required=False)


class PublishDatasetSerializer(serializers.Serializer):
    """Serializer for publishing a dataset."""

    superset_id = serializers.IntegerField(help_text="Superset dataset ID to publish")
    selected_columns = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_empty=True,
        help_text="List of column names to publish",
    )
    selected_metrics = serializers.ListField(
        child=serializers.DictField(),
        required=False,
        allow_empty=True,
        help_text="List of metrics to publish",
    )

    def validate_superset_id(self: "PublishDatasetSerializer", value: int) -> int:
        """Validate that the dataset ID exists in Superset."""
        from .superset_client import SupersetClientManager

        try:
            SupersetClientManager.get_dataset_by_id(value)
            return value
        except Exception:
            raise serializers.ValidationError("Dataset not found in Superset")


class PublishedDatasetSerializer(serializers.ModelSerializer):
    """Serializer for PublishedDataset model."""

    class Meta:
        """Meta options for PublishedDatasetSerializer."""

        model = PublishedDataset
        fields = [
            "id",
            "superset_id",
            "table_name",
            "database_name",
            "schema",
            "description",
            "selected_columns",
            "selected_metrics",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class DatasetDataSerializer(serializers.Serializer):
    """Serializer for dataset data response."""

    result = serializers.ListField(child=serializers.DictField())
    query_context = serializers.DictField(required=False)
