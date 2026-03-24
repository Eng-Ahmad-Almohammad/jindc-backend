"""Serializers for kpi app models."""

import logging
from datetime import datetime
from typing import Any, Optional

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from content.models import ContentNode, Governorate, MainPage
from content.serializers import GovernorateSerializer
from identity.models import User
from kpi.models import KPI, GovernorateKPI, KPIPlacement, KPIRefreshPeriod, KPIWithTrends, KPIWithTrendsPlacement
from kpi.utils import extract_kpi_value_from_chart, extract_trend_data_from_chart, update_kpi_with_trends_cache
from superset_integration.superset_client import SupersetClientManager
from workflow.models import WorkflowExecutionStatusChoices

logger = logging.getLogger(__name__)


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User model."""

    class Meta:
        """Meta options."""

        model = User
        fields = ["email", "full_name"]
        read_only_fields = ["id"]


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
    """Lightweight serializer for listing KPIs (uses cached DB values)."""

    placements = KPIPlacementSerializer(many=True, read_only=True)
    placements_count = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = KPI
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_chart_id",
            "refresh_period",
            "positive_change_color",
            "negative_change_color",
            "current_value",
            "previous_value",
            "current_year",
            "current_quarter",
            "icon",
            "icon_color",
            "unit_en",
            "unit_ar",
            "placements_count",
            "placements",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["__all__"]

    def get_placements_count(self: "KPIListSerializer", obj: KPI) -> int:
        """Get count of placements for this KPI."""
        return obj.placements.count()


class KPIAdminListSerializer(serializers.ModelSerializer):
    """Admin serializer for listing KPIs (uses cached DB values for fast response)."""

    placements = KPIPlacementSerializer(many=True, read_only=True)
    placements_count = serializers.SerializerMethodField()
    created_by = UserSerializer(read_only=True)
    status = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = KPI
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_chart_id",
            "refresh_period",
            "positive_change_color",
            "negative_change_color",
            "current_value",
            "previous_value",
            "current_year",
            "current_quarter",
            "last_snapshot_date",
            "icon",
            "icon_color",
            "unit_en",
            "unit_ar",
            "placements_count",
            "placements",
            "status",
            "created_at",
            "updated_at",
            "created_by",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "current_value"]

    def get_placements_count(self: "KPIAdminListSerializer", obj: KPI) -> int:
        """Get count of placements for this KPI."""
        return obj.placements.count()

    def get_status(self: "KPIAdminListSerializer", obj: KPI) -> str | None:
        """Get workflow status of the KPI."""
        return obj.workflow_status or WorkflowExecutionStatusChoices.DRAFT


class KPIDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for KPIs with all placements (uses cached DB values)."""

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
            "superset_chart_id",
            "refresh_period",
            "positive_change_color",
            "negative_change_color",
            "current_value",
            "previous_value",
            "current_year",
            "current_quarter",
            "last_snapshot_date",
            "icon",
            "icon_color",
            "unit_en",
            "unit_ar",
            "value",
            "placements",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_value(self: "KPIDetailSerializer", obj: KPI) -> Optional[str]:
        """Return cached value from database (fast, no Superset call)."""
        if obj.current_value is not None:
            return str(obj.current_value)
        return None


class KPIAdminDetailSerializer(serializers.ModelSerializer):
    """Admin detailed serializer for KPIs (uses cached DB values for fast response)."""

    placements = KPIPlacementSerializer(many=True, read_only=True)
    created_by = UserSerializer(read_only=True)
    status = serializers.SerializerMethodField()
    refresh_period_display = serializers.CharField(
        source="get_refresh_period_display",
        read_only=True,
    )

    class Meta:
        """Meta options."""

        model = KPI
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_chart_id",
            "refresh_period",
            "refresh_period_display",
            "positive_change_color",
            "negative_change_color",
            "current_value",
            "previous_value",
            "current_year",
            "current_quarter",
            "last_snapshot_date",
            "icon",
            "icon_color",
            "unit_en",
            "unit_ar",
            "placements",
            "created_at",
            "updated_at",
            "created_by",
            "status",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "current_value",
            "last_snapshot_date",
            "status",
        ]

    def get_status(self: "KPIAdminDetailSerializer", obj: KPI) -> str | None:
        """Get workflow status of the KPI."""
        return obj.workflow_status or WorkflowExecutionStatusChoices.DRAFT


class PlacementDataSerializer(serializers.Serializer):
    """Serializer for placement data within KPI creation."""

    place = serializers.ChoiceField(
        choices=["main", "gov", "topic", "section"],
        help_text=_("Place type: 'main', 'gov', 'topic', or 'section'"),
    )
    id = serializers.CharField(
        required=False,
        allow_blank=False,
        allow_null=True,
        help_text=_("Required if place='gov', 'topic', or 'section'. Entity ID"),
    )

    def validate(self: "PlacementDataSerializer", attrs: dict) -> dict:
        """Validate that required parameters are provided based on place type."""
        place = attrs.get("place")
        entity_id = attrs.get("id")

        if place in ["gov", "topic", "section"] and not entity_id:
            raise serializers.ValidationError(
                {
                    "id": [
                        _("Entity ID is required when place='%(place)s'")
                        % {"place": place},
                    ],
                },
                code="invalid_placement",
            )

        return attrs


class AvailablePlacementSerializer(serializers.Serializer):
    """Serializer for available placement entity."""

    id = serializers.CharField()
    name_en = serializers.CharField()
    name_ar = serializers.CharField()
    current_count = serializers.IntegerField()
    available = serializers.BooleanField()
    max_allowed = serializers.IntegerField(default=12)


class AvailablePlacementsResponseSerializer(serializers.Serializer):
    """Serializer for available placements response."""

    main = AvailablePlacementSerializer(many=True, required=False)
    governorates = AvailablePlacementSerializer(many=True, required=False)
    topics = AvailablePlacementSerializer(many=True, required=False)
    sections = AvailablePlacementSerializer(many=True, required=False)


class AvailableTopicForPlaceSerializer(serializers.Serializer):
    """Serializer for available topic or section within a place."""

    id = serializers.CharField()
    type = serializers.CharField()  # "topic" or "section"
    name_en = serializers.CharField()
    name_ar = serializers.CharField()
    current_count = serializers.IntegerField()
    available = serializers.BooleanField()
    max_allowed = serializers.IntegerField(default=8)


class PlaceWithAvailableTopicsSerializer(serializers.Serializer):
    """Serializer for a place with its available topics and sections."""

    id = serializers.CharField()
    name_en = serializers.CharField()
    name_ar = serializers.CharField()
    topics = AvailableTopicForPlaceSerializer(
        many=True,
        required=False,
    )  # Contains both topics and sections


class TopicWithAvailableSectionsSerializer(serializers.Serializer):
    """Serializer for a topic with its available sections."""

    id = serializers.CharField()
    name_en = serializers.CharField()
    name_ar = serializers.CharField()
    sections = AvailableTopicForPlaceSerializer(many=True, required=False)


class KPIWithTrendsAvailablePlacementsResponseSerializer(serializers.Serializer):
    """Serializer for available KPI With Trends placements response.

    Groups placements by place (main/governorates/topics), showing available topics and sections.
    """

    main = PlaceWithAvailableTopicsSerializer(required=False)
    governorates = PlaceWithAvailableTopicsSerializer(many=True, required=False)
    topics = TopicWithAvailableSectionsSerializer(many=True, required=False)


class KPICreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating KPIs with multiple placements.

    A KPI can be placed in multiple locations (main page, governorates, topics, sections).
    The placements field accepts a list of placement objects, each specifying:
    - place: "main", "gov", "topic", or "section"
    - id: Entity ID (required for gov, topic, section; not needed for main)

    Example placements:
    [
        {"place": "main"},
        {"place": "gov", "id": "01JDQKGOV000000000001"},
        {"place": "topic", "id": "01JDQKTOPIC00000000001"}
    ]
    """

    placements = PlacementDataSerializer(many=True, required=False, allow_empty=False)
    created_by = UserSerializer(read_only=True)

    class Meta:
        """Meta options."""

        model = KPI
        fields = [
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_chart_id",
            "refresh_period",
            "positive_change_color",
            "negative_change_color",
            "previous_value",
            "current_year",
            "current_quarter",
            "icon",
            "icon_color",
            "unit_en",
            "unit_ar",
            "placements",
            "created_by",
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

    def _get_effective_refresh_period(
        self: "KPICreateUpdateSerializer",
        attrs: dict,
    ) -> str:
        """Get effective refresh_period from attrs or instance, with fallback to default."""
        refresh_period = attrs.get("refresh_period")
        if refresh_period is None and self.instance is not None:
            refresh_period = self.instance.refresh_period
        return refresh_period or KPIRefreshPeriod.YEAR

    def _get_effective_year_quarter(
        self: "KPICreateUpdateSerializer",
        attrs: dict,
    ) -> tuple[int | None, int | None]:
        """Get effective current_year and current_quarter from attrs or instance."""
        current_year = attrs.get("current_year")
        current_quarter = attrs.get("current_quarter")

        if self.instance is not None:
            if current_year is None:
                current_year = self.instance.current_year
            if current_quarter is None:
                current_quarter = self.instance.current_quarter

        return current_year, current_quarter

    def _validate_year_quarter_for_refresh_period(
        self: "KPICreateUpdateSerializer",
        refresh_period: str,
        current_year: int | None,
        current_quarter: int | None,
    ) -> dict[str, list[str]]:
        """Validate year/quarter fields based on refresh_period."""
        errors: dict[str, list[str]] = {}

        if refresh_period == KPIRefreshPeriod.YEAR:
            if current_year is None:
                errors["current_year"] = [
                    _(
                        f"This field is required when refresh_period is set to '{KPIRefreshPeriod.YEAR}'.",
                    ),
                ]
        elif refresh_period == KPIRefreshPeriod.QUARTER:
            if current_year is None:
                errors["current_year"] = [
                    _(
                        f"This field is required when refresh_period is set to '{KPIRefreshPeriod.QUARTER}'.",
                    ),
                ]
            if current_quarter is None:
                errors["current_quarter"] = [
                    _(
                        f"This field is required when refresh_period is set to '{KPIRefreshPeriod.QUARTER}'.",
                    ),
                ]

        return errors

    def validate(self: "KPICreateUpdateSerializer", attrs: dict) -> dict:
        """Validate year/quarter requirement based on refresh_period.

        Business rules:
        - If refresh_period == YEAR: current_year is required; current_quarter is optional.
        - If refresh_period == QUARTER: both current_year and current_quarter are required.

        Also removes unnecessary fields from attrs to prevent storing unrelated data:
        - If refresh_period is YEAR: removes current_quarter
        - If refresh_period is QUARTER: keeps both fields
        """
        attrs = super().validate(attrs)

        refresh_period = self._get_effective_refresh_period(attrs)
        current_year, current_quarter = self._get_effective_year_quarter(attrs)

        errors = self._validate_year_quarter_for_refresh_period(
            refresh_period,
            current_year,
            current_quarter,
        )

        if errors:
            raise serializers.ValidationError(errors)

        # Remove unnecessary fields from attrs to prevent storing unrelated data
        if refresh_period == KPIRefreshPeriod.YEAR:
            # For yearly refresh, remove current_quarter (set to None)
            attrs["current_quarter"] = None
        elif refresh_period == KPIRefreshPeriod.QUARTER:
            attrs["current_year"] = None

        return attrs

    def validate_superset_chart_id(
        self: "KPICreateUpdateSerializer",
        value: str,
    ) -> str:
        """Ensure the chart exists in Superset and has type 'big'."""
        try:
            # Convert string to int for Superset API call
            chart_id = int(value)
        except (ValueError, TypeError):
            raise serializers.ValidationError(
                [_("Chart ID must be a valid integer.")],
                code="invalid_chart_id",
            )

        try:
            chart_details = SupersetClientManager.get_chart_by_id(chart_id)
            # Verify chart type is 'big'
            viz_type = chart_details.get("viz_type", "")
            if "big_number_total" not in viz_type.lower():
                raise serializers.ValidationError(
                    [_(f"Chart must have type 'big', but found '{viz_type}'")],
                    code="invalid_chart_id",
                )
        except serializers.ValidationError:
            raise
        except Exception as exc:  # pragma: no cover - relies on external service
            raise serializers.ValidationError(
                [_("Chart not found in Superset")],
                code="invalid_chart_id",
            ) from exc

        return value

    def validate_positive_change_color(
        self: "KPICreateUpdateSerializer",
        value: str,
    ) -> str:
        """Validate hex color code format."""
        import re

        if not re.match(r"^#[0-9A-Fa-f]{6}$", value):
            raise serializers.ValidationError(
                [_("Color must be a valid hex color code (e.g., #10b981)")],
                code="invalid_color",
            )
        return value

    def validate_negative_change_color(
        self: "KPICreateUpdateSerializer",
        value: str,
    ) -> str:
        """Validate hex color code format."""
        import re

        if not re.match(r"^#[0-9A-Fa-f]{6}$", value):
            raise serializers.ValidationError(
                [_("Color must be a valid hex color code (e.g., #ef4444)")],
                code="invalid_color",
            )
        return value

    def validate_icon_color(
        self: "KPICreateUpdateSerializer",
        value: str,
    ) -> str:
        """Validate hex color code format."""
        import re

        if not re.match(r"^#[0-9A-Fa-f]{6}$", value):
            raise serializers.ValidationError(
                [_("Color must be a valid hex color code (e.g., #10b981)")],
                code="invalid_color",
            )
        return value

    def validate_placements(self: "KPICreateUpdateSerializer", value: list) -> list:
        """Validate that placements array is not empty and check KPI limits per placement."""
        request = self.context.get("request")
        if request and hasattr(request, "method"):
            # For POST and PUT, placements must be provided and not empty
            if request.method in ["POST", "PUT"] and not value:
                raise serializers.ValidationError(
                    [_("At least one placement is required.")],
                    code="invalid",
                )
        # For PATCH, if placements are provided, they must not be empty
        elif value is not None and not value:
            raise serializers.ValidationError(
                [
                    _(
                        "Placements array cannot be empty. Omit the field to keep existing placements.",
                    ),
                ],
                code="invalid",
            )

        # Validate KPI limit per placement (max 12 KPIs per placement)
        if value:
            # Get the instance if updating (for PATCH/PUT)
            instance = self.instance if hasattr(self, "instance") else None

            for placement_data in value:
                # Resolve entity and content_type (returns None if entity doesn't exist)
                result = self._resolve_placement_entity(
                    placement_data,
                    raise_on_error=False,
                )
                if result:
                    content_type, entity, place = result
                    # Validate that ContentNode placements are published
                    if place in ["topic", "section"]:
                        # Entity is a ContentNode when place is topic or section
                        content_node = entity
                        if not content_node.is_published:
                            raise serializers.ValidationError(
                                {
                                    "placements": [
                                        _(
                                            f"Cannot place KPI on an unpublished {place}. "
                                            f"The {place} must be published first.",
                                        ),
                                    ],
                                },
                            )
                    # Check KPI limit for this placement
                    self._check_kpi_limit_for_placement(
                        content_type,
                        entity,
                        place,
                        exclude_kpi=instance,
                    )

        return value

    def create(
        self: "KPICreateUpdateSerializer",
        validated_data: dict,
    ) -> KPI:
        """Create KPI and its multiple placements, fetching initial value from chart.

        This method:
        1. Fetches the initial value from the Superset chart
        2. Creates the KPI with all metadata
        3. Creates all placements specified in the placements list
        """
        # Extract placements data (list of placement objects)
        placements_data = validated_data.pop("placements", [])

        # Fetch initial value from chart
        superset_chart_id = validated_data.get("superset_chart_id")
        if superset_chart_id:
            try:
                # Use existing function to extract value from chart
                value = extract_kpi_value_from_chart(superset_chart_id)

                if value is not None:
                    # Set initial current_value and snapshot date
                    validated_data["current_value"] = value
                    validated_data["last_snapshot_date"] = datetime.now()
                else:
                    raise serializers.ValidationError(
                        [_("Failed to fetch initial value for KPI chart")],
                        code="invalid",
                    )
            except Exception as exc:
                # Log error but don't fail KPI creation if value fetch fails
                logger.warning(
                    "Failed to fetch initial value for KPI chart %s: %s",
                    superset_chart_id,
                    exc,
                )
                raise serializers.ValidationError(
                    [_("Failed to fetch initial value for KPI chart")],
                    code="invalid",
                )

        # Set created_by from request user if available
        request = self.context.get("request")
        if request and hasattr(request, "user") and request.user.is_authenticated:
            validated_data["created_by"] = request.user

        # Create the KPI
        kpi = KPI.objects.create(**validated_data)

        # Create all placements (KPI can be placed in multiple locations)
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

    def _resolve_placement_entity(  # noqa: C901
        self: "KPICreateUpdateSerializer",
        placement_data: dict,
        raise_on_error: bool = True,
    ) -> tuple[ContentType, Any, str] | None:
        """Resolve entity and content_type from placement data.

        Args:
            placement_data: Dictionary with 'place' and optionally 'id'
            raise_on_error: If True, raise ValidationError on invalid data. If False, return None.

        Returns:
            Tuple of (content_type, entity, place) or None if entity not found and raise_on_error=False

        Raises:
            ValidationError: If raise_on_error=True and entity is invalid or not found
        """
        place = placement_data["place"]
        entity_id = placement_data.get("id")

        entity = None
        content_type = None

        if place == "main":
            entity = MainPage.objects.first()
            if not entity:
                if raise_on_error:
                    raise serializers.ValidationError(
                        {"placements": [_("MainPage does not exist")]},
                        code="invalid",
                    )
                return None
            content_type = ContentType.objects.get_for_model(MainPage)

        elif place == "gov":
            if not entity_id:
                if raise_on_error:
                    raise serializers.ValidationError(
                        {"placements": [_("Entity ID is required when place='gov'")]},
                        code="invalid",
                    )
                return None
            try:
                entity = Governorate.objects.get(id=entity_id)
                content_type = ContentType.objects.get_for_model(Governorate)
            except Governorate.DoesNotExist:
                if raise_on_error:
                    raise serializers.ValidationError(
                        {
                            "placements": [
                                _(f"Governorate with id '{entity_id}' not found"),
                            ],
                        },
                        code="invalid",
                    )
                return None

        elif place in ["topic", "section"]:
            if not entity_id:
                if raise_on_error:
                    raise serializers.ValidationError(
                        {
                            "placements": [
                                _(
                                    "Entity ID is required when place='topic' or 'section'",
                                ),
                            ],
                        },
                        code="invalid",
                    )
                return None
            try:
                entity = ContentNode.objects.get(id=entity_id)
                # Verify type matches
                if place == "topic" and entity.type != "topic":
                    if raise_on_error:
                        raise serializers.ValidationError(
                            {
                                "placements": [
                                    _(
                                        f"ContentNode with id '{entity_id}' is not a topic",
                                    ),
                                ],
                            },
                            code="invalid",
                        )
                    return None
                if place == "section" and entity.type != "section":
                    if raise_on_error:
                        raise serializers.ValidationError(
                            {
                                "placements": [
                                    _(
                                        f"ContentNode with id '{entity_id}' is not a section",
                                    ),
                                ],
                            },
                            code="invalid",
                        )
                    return None
                content_type = ContentType.objects.get_for_model(ContentNode)
            except ContentNode.DoesNotExist:
                if raise_on_error:
                    raise serializers.ValidationError(
                        {
                            "placements": [
                                _(f"ContentNode with id '{entity_id}' not found"),
                            ],
                        },
                        code="invalid",
                    )
                return None

        if content_type and entity:
            return (content_type, entity, place)
        return None

    def _check_kpi_limit_for_placement(
        self: "KPICreateUpdateSerializer",
        content_type: ContentType,
        entity: Any,
        place: str,
        exclude_kpi: KPI | None = None,
    ) -> None:
        """Check if placement has reached the maximum KPI limit (12 KPIs).

        Args:
            content_type: ContentType of the placement entity
            entity: The placement entity (MainPage, Governorate, or ContentNode)
            place: Place type string ("main", "gov", "topic", "section")
            exclude_kpi: KPI to exclude from count (for updates)

        Raises:
            ValidationError: If placement has reached the limit of 12 KPIs
        """
        # Count existing KPIs for this placement
        existing_placements = KPIPlacement.objects.filter(
            content_type=content_type,
            object_id=str(entity.id),
        )

        # Exclude current KPI if provided (for updates)
        if exclude_kpi:
            existing_placements = existing_placements.exclude(kpi=exclude_kpi)

        kpi_count = existing_placements.values("kpi").distinct().count()

        # Check if adding this KPI would exceed the limit
        if kpi_count >= 12:
            entity_name = entity.name_en if hasattr(entity, "name_en") else str(entity)
            raise serializers.ValidationError(
                {
                    "placements": [
                        _(
                            f"Maximum of 12 KPIs allowed per placement. "
                            f"'{entity_name}' ({place}) already has 12 KPIs.",
                        ),
                    ],
                },
                code="max_kpis_exceeded",
            )

    def _create_placement(
        self: "KPICreateUpdateSerializer",
        kpi: KPI,
        placement_data: dict,
    ) -> None:
        """Create a placement for the KPI."""
        # Resolve entity and content_type (raises ValidationError if invalid)
        result = self._resolve_placement_entity(placement_data, raise_on_error=True)
        if not result:
            return  # Should not happen if raise_on_error=True, but safety check
        content_type, entity, place = result

        # Check if placement already exists (to prevent duplicates within the same request)
        if KPIPlacement.objects.filter(
            kpi=kpi,
            content_type=content_type,
            object_id=str(entity.id),
        ).exists():
            # Skip duplicate placement - already exists
            return

        # Safety check: Verify KPI limit per placement (max 12 KPIs)
        self._check_kpi_limit_for_placement(
            content_type,
            entity,
            place,
            exclude_kpi=kpi,
        )

        # Create placement
        KPIPlacement.objects.create(
            kpi=kpi,
            content_type=content_type,
            object_id=str(entity.id),
        )


class KPIAdminRefreshSerializer(serializers.Serializer):
    """Serializer for KPI refresh endpoint.

    Controls whether to save current_value as previous_value before fetching new value.
    """

    save_current_as_previous = serializers.BooleanField(
        default=True,
        help_text=_(
            "If true: Move current_value → previous_value, then fetch new from Superset → current_value. "
            "If false: Only fetch new from Superset → current_value (previous_value unchanged).",
        ),
    )


# ============================================================
# =============== KPI With Trends Serializers ===============
# ============================================================


class KPIWithTrendsPlacementSerializer(serializers.ModelSerializer):
    """Serializer for KPI With Trends placement information."""

    place_type = serializers.SerializerMethodField()
    place_id = serializers.CharField(source="object_id", read_only=True)
    place_info = serializers.SerializerMethodField()
    topic_id = serializers.CharField(source="topic.id", read_only=True)
    topic_info = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = KPIWithTrendsPlacement
        fields = [
            "id",
            "place_type",
            "place_id",
            "place_info",
            "topic_id",
            "topic_info",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_place_type(
        self: "KPIWithTrendsPlacementSerializer",
        obj: KPIWithTrendsPlacement,
    ) -> str:
        """Get the type of place (main or gov)."""
        content_type = obj.content_type
        if content_type.model == "mainpage":
            return "main"
        elif content_type.model == "governorate":
            return "gov"
        elif content_type.model == "contentnode":
            return "topic"
        return "unknown"

    def get_place_info(
        self: "KPIWithTrendsPlacementSerializer",
        obj: KPIWithTrendsPlacement,
    ) -> dict | None:
        """Get basic information about the place (MainPage or Governorate)."""
        place = obj.place
        if place is None:
            return None

        content_type = obj.content_type
        if content_type.model == "mainpage":
            return {
                "id": str(place.id),
                "type": "mainpage",
            }
        elif content_type.model == "governorate":
            return {
                "id": str(place.id),
                "code": place.code,
                "name_en": place.name_en,
                "name_ar": place.name_ar,
            }
        return None

    def get_topic_info(
        self: "KPIWithTrendsPlacementSerializer",
        obj: KPIWithTrendsPlacement,
    ) -> dict | None:
        """Get basic information about the topic or section."""
        topic = obj.topic
        if topic is None:
            return None

        return {
            "id": str(topic.id),
            "type": topic.type,
            "name_en": topic.name_en,
            "name_ar": topic.name_ar,
        }


class KPIWithTrendsListSerializer(serializers.ModelSerializer):
    """Admin serializer for listing KPI With Trends (uses cached DB values)."""

    placements = KPIWithTrendsPlacementSerializer(many=True, read_only=True)
    placements_count = serializers.SerializerMethodField()
    created_by = UserSerializer(read_only=True)
    status = serializers.SerializerMethodField()
    created_by = UserSerializer(read_only=True)

    class Meta:
        """Meta options."""

        model = KPIWithTrends
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_chart_id",
            "source_en",
            "source_ar",
            "icon",
            "unit_en",
            "unit_ar",
            "x_axis_label_en",
            "x_axis_label_ar",
            "y_axis_label_en",
            "y_axis_label_ar",
            "positive_change_color",
            "negative_change_color",
            "cached_value",
            "cached_year",
            "cached_trend_points",
            "cached_trend_color",
            "last_cached_at",
            "cache_refresh_interval_hours",
            "max_cached_trend_points",
            "placements_count",
            "placements",
            "status",
            "created_at",
            "updated_at",
            "created_by",
            "created_by",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "cached_value",
            "cached_year",
            "cached_trend_points",
            "last_cached_at",
        ]

    def get_placements_count(
        self: "KPIWithTrendsListSerializer",
        obj: KPIWithTrends,
    ) -> int:
        """Get count of placements for this KPI With Trends."""
        return obj.placements.count()

    def get_status(
        self: "KPIWithTrendsListSerializer",
        obj: KPIWithTrends,
    ) -> str | None:
        """Get workflow status of the KPI With Trends."""
        return obj.workflow_status or WorkflowExecutionStatusChoices.DRAFT


class KPIWithTrendsDetailSerializer(serializers.ModelSerializer):
    """Admin detailed serializer for KPI With Trends (uses cached DB values)."""

    placements = KPIWithTrendsPlacementSerializer(many=True, read_only=True)
    created_by = UserSerializer(read_only=True)

    class Meta:
        """Meta options."""

        model = KPIWithTrends
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_chart_id",
            "source_en",
            "source_ar",
            "icon",
            "unit_en",
            "unit_ar",
            "x_axis_label_en",
            "x_axis_label_ar",
            "y_axis_label_en",
            "y_axis_label_ar",
            "positive_change_color",
            "negative_change_color",
            "cached_value",
            "cached_year",
            "cached_trend_points",
            "cached_trend_color",
            "last_cached_at",
            "cache_refresh_interval_hours",
            "max_cached_trend_points",
            "placements",
            "created_at",
            "updated_at",
            "created_by",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "cached_value",
            "cached_year",
            "cached_trend_points",
            "last_cached_at",
        ]


class KPIWithTrendsPublicSerializer(serializers.ModelSerializer):
    """Public serializer for KPI With Trends (uses cached DB values, read-only).

    Lightweight serializer for public endpoints, includes only essential fields.
    """

    class Meta:
        """Meta options."""

        model = KPIWithTrends
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "source_en",
            "source_ar",
            "icon",
            "unit_en",
            "unit_ar",
            "x_axis_label_en",
            "x_axis_label_ar",
            "y_axis_label_en",
            "y_axis_label_ar",
            "positive_change_color",
            "negative_change_color",
            "cached_value",
            "cached_year",
            "cached_trend_points",
            "cached_trend_color",
        ]
        read_only_fields = ["__all__"]


class SectionPublicSerializer(serializers.Serializer):
    """Public serializer for a section with basic information."""

    id = serializers.CharField()
    name_en = serializers.CharField()
    name_ar = serializers.CharField()
    description_en = serializers.CharField(allow_null=True, required=False)
    description_ar = serializers.CharField(allow_null=True, required=False)
    icon = serializers.CharField(allow_null=True, required=False)


class TopicPublicSerializer(serializers.Serializer):
    """Public serializer for a topic with basic information and sections."""

    id = serializers.CharField()
    name_en = serializers.CharField()
    name_ar = serializers.CharField()
    description_en = serializers.CharField(allow_null=True, required=False)
    description_ar = serializers.CharField(allow_null=True, required=False)
    icon = serializers.CharField(allow_null=True, required=False)
    sections = SectionPublicSerializer(many=True, required=False)


class TopicsPublicResponseSerializer(serializers.Serializer):
    """Serializer for public topics list response."""

    topics = TopicPublicSerializer(many=True)


class KPIWithTrendsPlacementDataSerializer(serializers.Serializer):
    """Serializer for placement data within KPI With Trends creation.

    Placement structure:
    - place: "main", "gov", or "topic" (required)
    - place_id: ID of MainPage, Governorate, or Topic ContentNode
      (optional for 'main', required for 'gov' and 'topic')
    - topic_id: ID of the topic or section ContentNode (required)
      - For 'main' and 'gov': must be a topic (type="topic")
      - For 'topic': must be a section (type="section") where parent is the topic

    Note: For 'main', place_id is optional since there's only one MainPage instance.
    """

    place = serializers.ChoiceField(
        choices=["main", "gov", "topic"],
        help_text=_("Place type: 'main', 'gov', or 'topic'"),
    )
    place_id = serializers.CharField(
        required=False,
        allow_blank=False,
        allow_null=True,
        help_text=_(
            "ID of MainPage, Governorate, or Topic ContentNode "
            "(optional for 'main', required for 'gov' and 'topic')",
        ),
    )
    topic_id = serializers.CharField(
        required=True,
        allow_blank=False,
        help_text=_("ID of the topic or section ContentNode"),
    )

    def validate(self: "KPIWithTrendsPlacementDataSerializer", attrs: dict) -> dict:
        """Validate that place_id and topic_id are valid."""
        place = attrs.get("place")
        place_id = attrs.get("place_id")
        topic_id = attrs.get("topic_id")

        # Validate place_id based on place type
        self._validate_place_id(place, place_id)

        # Validate topic_id based on business rules
        self._validate_topic_id(topic_id, place, place_id)

        return attrs

    def _validate_place_id(
        self: "KPIWithTrendsPlacementDataSerializer",
        place: str,
        place_id: str | None,
    ) -> None:
        """Validate place_id based on place type."""
        if place == "main":
            self._validate_main_place_id(place_id)
        elif place == "gov":
            self._validate_gov_place_id(place_id)
        elif place == "topic":
            self._validate_topic_place_id(place_id)

    def _validate_main_place_id(
        self: "KPIWithTrendsPlacementDataSerializer",
        place_id: str | None,
    ) -> None:
        """Validate place_id for main place type."""
        if place_id:
            try:
                MainPage.objects.get(id=place_id)
            except MainPage.DoesNotExist:
                raise serializers.ValidationError(
                    {"place_id": [_(f"MainPage with id '{place_id}' not found")]},
                    code="invalid",
                )

    def _validate_gov_place_id(
        self: "KPIWithTrendsPlacementDataSerializer",
        place_id: str | None,
    ) -> None:
        """Validate place_id for gov place type."""
        if not place_id:
            raise serializers.ValidationError(
                {"place_id": [_("place_id is required when place='gov'")]},
                code="invalid",
            )
        try:
            Governorate.objects.get(id=place_id)
        except Governorate.DoesNotExist:
            raise serializers.ValidationError(
                {"place_id": [_(f"Governorate with id '{place_id}' not found")]},
                code="invalid",
            )

    def _validate_topic_place_id(
        self: "KPIWithTrendsPlacementDataSerializer",
        place_id: str | None,
    ) -> None:
        """Validate place_id for topic place type."""
        if not place_id:
            raise serializers.ValidationError(
                {"place_id": [_("place_id is required when place='topic'")]},
                code="invalid",
            )
        try:
            ContentNode.objects.get(id=place_id, type="topic")
        except ContentNode.DoesNotExist:
            raise serializers.ValidationError(
                {"place_id": [_(f"Topic with id '{place_id}' not found")]},
                code="invalid",
            )

    def _validate_topic_id(
        self: "KPIWithTrendsPlacementDataSerializer",
        topic_id: str,
        place: str,
        place_id: str | None,
    ) -> None:
        """Validate topic_id based on business rules.

        Business rules:
        - Main Page and Governorate: topic_id must be a topic (type="topic")
        - Topic detail pages: topic_id must be a section (type="section") and parent must be the topic
        """
        try:
            content_node = ContentNode.objects.get(id=topic_id)
            if content_node.type not in ["topic", "section"]:
                raise serializers.ValidationError(
                    {
                        "topic_id": [
                            _(
                                f"ContentNode with id '{topic_id}' must be a topic or section",
                            ),
                        ],
                    },
                    code="invalid",
                )

            # Business rule: Main Page and Governorate can only have topics
            if place in ["main", "gov"] and content_node.type != "topic":
                error_msg = (
                    f"For Main Page and Governorate placements, topic_id must be a topic "
                    f"(type='topic'), but found '{content_node.type}'"
                )
                raise serializers.ValidationError(
                    {
                        "topic_id": [
                            _(error_msg),
                        ],
                    },
                    code="invalid",
                )

            # Business rule: Topic detail pages can only have sections, and section's parent must be the topic
            if place == "topic":
                if content_node.type != "section":
                    raise serializers.ValidationError(
                        {
                            "topic_id": [
                                _(
                                    f"For Topic detail page placements, topic_id must be a section "
                                    f"(type='section'), but found '{content_node.type}'",
                                ),
                            ],
                        },
                        code="invalid",
                    )
                # Validate that the section's parent is the topic (place_id)
                if not place_id:
                    raise serializers.ValidationError(
                        {
                            "topic_id": [
                                _(
                                    "place_id is required when place='topic' to validate section parent",
                                ),
                            ],
                        },
                        code="invalid",
                    )
                    if content_node.parent_id != place_id:
                        raise serializers.ValidationError(
                            {
                                "topic_id": [
                                    _(
                                        f"Section with id '{topic_id}' must be a child of topic "
                                        f"'{place_id}', but its parent is '{content_node.parent_id}'",
                                    ),
                                ],
                            },
                            code="invalid",
                        )
            # Validate that ContentNode (topic or section) is published
            if not content_node.is_published:
                node_type = "topic" if content_node.type == "topic" else "section"
                raise serializers.ValidationError(
                    {
                        "topic_id": [
                            _(
                                f"Cannot place KPI With Trends on an unpublished {node_type}. "
                                f"The {node_type} must be published first.",
                            ),
                        ],
                    },
                    code="invalid",
                )
        except ContentNode.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "topic_id": [
                        _(
                            f"ContentNode (topic or section) with id '{topic_id}' not found",
                        ),
                    ],
                },
                code="invalid",
            )


class KPIWithTrendsCreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating KPI With Trends with placements.

    A KPI With Trends can be placed on MainPage or Governorate, associated with a Topic or Section.
    The placements field accepts a list of placement objects, each specifying:
    - place: "main" or "gov"
    - place_id: ID of MainPage or Governorate
    - topic_id: ID of the topic or section ContentNode

    Example placements:
    [
        {"place": "main", "place_id": "01JDQKMAINPAGE0000000001", "topic_id": "01JDQKTOPIC00000000001"},
        {"place": "gov", "place_id": "01JDQKGOV000000000001", "topic_id": "01JDQKSECTION0000000001"}
    ]
    """

    placements = KPIWithTrendsPlacementDataSerializer(
        many=True,
        required=False,
        allow_empty=False,
    )
    created_by = UserSerializer(read_only=True)

    class Meta:
        """Meta options."""

        model = KPIWithTrends
        fields = [
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_chart_id",
            "source_en",
            "source_ar",
            "icon",
            "unit_en",
            "unit_ar",
            "x_axis_label_en",
            "x_axis_label_ar",
            "y_axis_label_en",
            "y_axis_label_ar",
            "positive_change_color",
            "negative_change_color",
            "cached_trend_color",
            "cache_refresh_interval_hours",
            "max_cached_trend_points",
            "placements",
            "created_by",
        ]

    def __init__(
        self: "KPIWithTrendsCreateUpdateSerializer",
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

    def validate_superset_chart_id(
        self: "KPIWithTrendsCreateUpdateSerializer",
        value: str,
    ) -> str:
        """Ensure the chart exists in Superset and has type 'big_number'."""
        try:
            # Convert string to int for Superset API call
            chart_id = int(value)
        except (ValueError, TypeError):
            raise serializers.ValidationError(
                [_("Chart ID must be a valid integer.")],
                code="invalid",
            )

        try:
            chart_details = SupersetClientManager.get_chart_by_id(chart_id)
            # Verify chart type is 'big_number' (for big_number_with_trend)
            viz_type = chart_details.get("viz_type", "")
            if viz_type != "big_number":
                raise serializers.ValidationError(
                    [_(f"Chart must have type 'big_number', but found '{viz_type}'")],
                    code="invalid",
                )
        except serializers.ValidationError:
            raise
        except Exception as exc:  # pragma: no cover - relies on external service
            raise serializers.ValidationError(
                [_("Chart not found in Superset")],
                code="invalid",
            ) from exc

        return value

    def validate_positive_change_color(
        self: "KPIWithTrendsCreateUpdateSerializer",
        value: str,
    ) -> str:
        """Validate hex color code format."""
        import re

        if not re.match(r"^#[0-9A-Fa-f]{6}$", value):
            raise serializers.ValidationError(
                [_("Color must be a valid hex color code (e.g., #10b981)")],
                code="invalid",
            )
        return value

    def validate_negative_change_color(
        self: "KPIWithTrendsCreateUpdateSerializer",
        value: str,
    ) -> str:
        """Validate hex color code format."""
        import re

        if not re.match(r"^#[0-9A-Fa-f]{6}$", value):
            raise serializers.ValidationError(
                [_("Color must be a valid hex color code (e.g., #ef4444)")],
                code="invalid",
            )
        return value

    def validate_cached_trend_color(
        self: "KPIWithTrendsCreateUpdateSerializer",
        value: str,
    ) -> str:
        """Validate hex color code format."""
        import re

        if not re.match(r"^#[0-9A-Fa-f]{6}$", value):
            raise serializers.ValidationError(
                [_("Color must be a valid hex color code (e.g., #10b981)")],
                code="invalid_color",
            )
        return value

    def validate_placements(
        self: "KPIWithTrendsCreateUpdateSerializer",
        value: list,
    ) -> list:
        """Validate that placements array is not empty and check limits."""
        request = self.context.get("request")
        if request and hasattr(request, "method"):
            # For POST and PUT, placements must be provided and not empty
            if request.method in ["POST", "PUT"] and not value:
                raise serializers.ValidationError(
                    [_("At least one placement is required.")],
                    code="invalid",
                )
        # For PATCH, if placements are provided, they must not be empty
        elif value is not None and not value:
            raise serializers.ValidationError(
                [
                    _(
                        "Placements array cannot be empty. Omit the field to keep existing placements.",
                    ),
                ],
                code="invalid",
            )

        # Validate KPI With Trends limit per placement (max 8 per place per topic)
        if value:
            # Get the instance if updating (for PATCH/PUT)
            instance = self.instance if hasattr(self, "instance") else None

            for placement_data in value:
                # Check limit for this placement
                self._check_kpi_with_trends_limit_for_placement(
                    placement_data,
                    exclude_kpi_with_trends=instance,
                )

        return value

    @transaction.atomic
    def create(
        self: "KPIWithTrendsCreateUpdateSerializer",
        validated_data: dict,
    ) -> KPIWithTrends:
        """Create KPI With Trends, placements, and initialize cache data."""
        # Extract placements data
        placements_data = validated_data.pop("placements", [])

        # Set created_by from request user if available
        request = self.context.get("request")
        if request and hasattr(request, "user") and request.user.is_authenticated:
            validated_data["created_by"] = request.user

        # Create the KPI With Trends
        kpi_with_trends = KPIWithTrends.objects.create(**validated_data)

        # Initialize cache with fresh trend data from Superset if available.
        try:
            trend_data = extract_trend_data_from_chart(
                kpi_with_trends.superset_chart_id,
            )
            if trend_data:
                update_kpi_with_trends_cache(kpi_with_trends, trend_data)
        except Exception as exc:
            logger.warning(
                "Failed to initialize trend cache for KPI With Trends %s: %s",
                kpi_with_trends.id,
                exc,
            )

        # Create all placements
        for placement_data in placements_data:
            self._create_placement(kpi_with_trends, placement_data)

        return kpi_with_trends

    def update(
        self: "KPIWithTrendsCreateUpdateSerializer",
        instance: KPIWithTrends,
        validated_data: dict,
    ) -> KPIWithTrends:
        """Update KPI With Trends and replace all placements if provided."""
        # Extract placements data
        placements_data = validated_data.pop("placements", None)

        # Update KPI With Trends fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # If placements are provided in the request, delete all existing and recreate
        if placements_data is not None:
            # Delete all existing placements
            instance.placements.all().delete()

            # Create new placements
            for placement_data in placements_data:
                self._create_placement(instance, placement_data)

        return instance

    def _create_placement(
        self: "KPIWithTrendsCreateUpdateSerializer",
        kpi_with_trends: KPIWithTrends,
        placement_data: dict,
    ) -> KPIWithTrendsPlacement:
        """Create a placement for a KPI With Trends.

        Args:
            kpi_with_trends: The KPIWithTrends instance
            placement_data: Dictionary with 'place', 'place_id', and 'topic_id'

        Returns:
            Created KPIWithTrendsPlacement instance

        Raises:
            ValidationError: If placement data is invalid
        """
        place = placement_data.get("place")
        place_id = placement_data.get("place_id")
        topic_id = placement_data.get("topic_id")

        # Get place entity and content type
        content_type, place_entity = self._get_place_entity(place, place_id)

        # Get topic
        topic = self._get_topic_entity(topic_id)

        # Create placement
        placement = KPIWithTrendsPlacement.objects.create(
            kpi_with_trends=kpi_with_trends,
            content_type=content_type,
            object_id=str(place_entity.id),
            topic=topic,
        )

        return placement

    def _get_place_entity(
        self: "KPIWithTrendsCreateUpdateSerializer",
        place: str,
        place_id: str | None,
    ) -> tuple[ContentType, MainPage | Governorate | ContentNode]:
        """Get place entity and content type based on place type."""
        if place == "main":
            return self._get_main_place_entity(place_id)
        elif place == "gov":
            return self._get_gov_place_entity(place_id)
        elif place == "topic":
            return self._get_topic_place_entity(place_id)

        raise serializers.ValidationError(
            {
                "placements": [
                    _("Invalid place type. Must be 'main', 'gov', or 'topic'"),
                ],
            },
            code="invalid_placement",
        )

    def _get_main_place_entity(
        self: "KPIWithTrendsCreateUpdateSerializer",
        place_id: str | None,
    ) -> tuple[ContentType, MainPage]:
        """Get MainPage entity and content type."""
        content_type = ContentType.objects.get_for_model(MainPage)
        if place_id:
            try:
                place_entity = MainPage.objects.get(id=place_id)
            except MainPage.DoesNotExist:
                raise serializers.ValidationError(
                    {"placements": [_("MainPage not found")]},
                    code="invalid_placement",
                )
        else:
            place_entity = MainPage.objects.first()
            if not place_entity:
                raise serializers.ValidationError(
                    {"placements": [_("MainPage does not exist")]},
                    code="invalid_placement",
                )
        return (content_type, place_entity)

    def _get_gov_place_entity(
        self: "KPIWithTrendsCreateUpdateSerializer",
        place_id: str | None,
    ) -> tuple[ContentType, Governorate]:
        """Get Governorate entity and content type."""
        if not place_id:
            raise serializers.ValidationError(
                {"placements": [_("place_id is required when place='gov'")]},
                code="invalid_placement",
            )
        content_type = ContentType.objects.get_for_model(Governorate)
        try:
            place_entity = Governorate.objects.get(id=place_id)
        except Governorate.DoesNotExist:
            raise serializers.ValidationError(
                {"placements": [_("Governorate not found")]},
                code="invalid_placement",
            )
        return (content_type, place_entity)

    def _get_topic_place_entity(
        self: "KPIWithTrendsCreateUpdateSerializer",
        place_id: str | None,
    ) -> tuple[ContentType, ContentNode]:
        """Get Topic ContentNode entity and content type."""
        if not place_id:
            raise serializers.ValidationError(
                {"placements": [_("place_id is required when place='topic'")]},
                code="invalid_placement",
            )
        content_type = ContentType.objects.get_for_model(ContentNode)
        try:
            place_entity = ContentNode.objects.get(id=place_id, type="topic")
        except ContentNode.DoesNotExist:
            raise serializers.ValidationError(
                {"placements": [_("Topic not found")]},
                code="invalid_placement",
            )
        return (content_type, place_entity)

    def _get_topic_entity(
        self: "KPIWithTrendsCreateUpdateSerializer",
        topic_id: str,
    ) -> ContentNode:
        """Get topic or section entity."""
        try:
            content_node = ContentNode.objects.get(
                id=topic_id,
                type__in=["topic", "section"],
            )
        except ContentNode.DoesNotExist:
            raise serializers.ValidationError(
                {
                    "placements": [
                        _("ContentNode (topic or section) not found or invalid type"),
                    ],
                },
                code="invalid_placement",
            )
        return content_node

    def _check_kpi_with_trends_limit_for_placement(
        self: "KPIWithTrendsCreateUpdateSerializer",
        placement_data: dict,
        exclude_kpi_with_trends: KPIWithTrends | None = None,
    ) -> None:
        """Check if placement has reached the maximum KPI With Trends limit (8 per place per topic).

        Args:
            placement_data: Dictionary with 'place', 'place_id', and 'topic_id'
            exclude_kpi_with_trends: KPIWithTrends to exclude from count (for updates)

        Raises:
            ValidationError: If placement has reached the limit of 8 KPI With Trends
        """
        place = placement_data.get("place")
        place_id = placement_data.get("place_id")
        topic_id = placement_data.get("topic_id")
        # Get place entity and content type
        try:
            content_type, place_entity = self._get_place_entity(place, place_id)
        except serializers.ValidationError:
            # If place validation fails, skip limit check (will be caught by other validation)
            return

        # Get topic entity
        try:
            topic = self._get_topic_entity(topic_id)
        except serializers.ValidationError:
            # If topic validation fails, skip limit check (will be caught by other validation)
            return

        # Count existing KPI With Trends for this (place, topic) combination
        existing_placements = KPIWithTrendsPlacement.objects.filter(
            content_type=content_type,
            object_id=str(place_entity.id),
            topic=topic,
        )

        # Exclude current KPI With Trends if updating
        if exclude_kpi_with_trends:
            existing_placements = existing_placements.exclude(
                kpi_with_trends=exclude_kpi_with_trends,
            )

        current_count = existing_placements.count()

        # Check limit (max 8 KPI With Trends per place per topic)
        if current_count >= 8:
            # Get entity names for error message
            place_name = getattr(place_entity, "name_en", None) or str(place_entity)
            topic_name = topic.name_en if topic else "Unknown"
            raise serializers.ValidationError(
                {
                    "placements": [
                        _(
                            f"Maximum of 8 KPI With Trends allowed per place per topic. "
                            f"'{topic_name}' on '{place_name}' ({place}) already has 8 KPI With Trends.",
                        ),
                    ],
                },
                code="invalid",
            )


# ============================================================
# =============== Governorate KPI Serializers ===============
# ============================================================


class GovernorateKPIListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing Governorate KPIs (public, uses cached DB values)."""

    governorate = GovernorateSerializer(read_only=True)

    class Meta:
        """Meta options."""

        model = GovernorateKPI
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_chart_id",
            "cached_value",
            "unit_en",
            "unit_ar",
            "governorate",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["__all__"]

    def get_governorate(
        self: "GovernorateKPIListSerializer",
        obj: GovernorateKPI,
    ) -> dict:
        """Return basic governorate info."""
        gov = obj.governorate
        return {
            "id": str(gov.id),
            "code": gov.code,
            "name_en": gov.name_en,
            "name_ar": gov.name_ar,
        }


class GovernorateKPIAdminListSerializer(serializers.ModelSerializer):
    """Admin serializer for listing Governorate KPIs (uses cached DB values for fast response)."""

    governorate = GovernorateSerializer(read_only=True)
    created_by = UserSerializer(read_only=True)
    status = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = GovernorateKPI
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_chart_id",
            "cached_value",
            "unit_en",
            "unit_ar",
            "governorate",
            "status",
            "created_at",
            "updated_at",
            "created_by",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "cached_value"]

    def get_status(
        self: "GovernorateKPIAdminListSerializer",
        obj: GovernorateKPI,
    ) -> str | None:
        """Get workflow status of the Governorate KPI."""
        return obj.workflow_status or WorkflowExecutionStatusChoices.DRAFT


class GovernorateKPIAdminDetailSerializer(serializers.ModelSerializer):
    """Admin detailed serializer for Governorate KPIs (uses cached DB values for fast response)."""

    governorate = GovernorateSerializer(read_only=True)
    created_by = UserSerializer(read_only=True)
    status = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = GovernorateKPI
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_chart_id",
            "cached_value",
            "unit_en",
            "unit_ar",
            "governorate",
            "status",
            "created_at",
            "updated_at",
            "created_by",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "cached_value",
            "status",
        ]

    def get_status(
        self: "GovernorateKPIAdminDetailSerializer",
        obj: GovernorateKPI,
    ) -> str | None:
        """Get workflow status of the Governorate KPI."""
        return obj.workflow_status or WorkflowExecutionStatusChoices.DRAFT


class GovernorateKPICreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating Governorate KPIs.

    Business rules:
    - Superset chart must exist and have viz_type containing 'big' (same as KPI)
    - Maximum 5 GovernorateKPIs per governorate
    """

    created_by = UserSerializer(read_only=True)

    class Meta:
        """Meta options."""

        model = GovernorateKPI
        fields = [
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
            "superset_chart_id",
            "cached_value",
            "unit_en",
            "unit_ar",
            "governorate",
            "created_by",
        ]
        read_only_fields = ["cached_value"]

    def validate_superset_chart_id(
        self: "GovernorateKPICreateUpdateSerializer",
        value: str,
    ) -> str:
        """Ensure the chart exists in Superset and has type 'big' (same as KPI)."""
        try:
            chart_id = int(value)
        except (ValueError, TypeError):
            raise serializers.ValidationError(
                [_("Chart ID must be a valid integer.")],
                code="invalid_chart_id",
            )

        try:
            chart_details = SupersetClientManager.get_chart_by_id(chart_id)
            viz_type = chart_details.get("viz_type", "")
            if "big_number_total" not in viz_type.lower():
                raise serializers.ValidationError(
                    [_(f"Chart must have type 'big', but found '{viz_type}'")],
                    code="invalid_chart_id",
                )
        except serializers.ValidationError:
            raise
        except Exception as exc:  # pragma: no cover - relies on external service
            raise serializers.ValidationError(
                [_("Chart not found in Superset")],
                code="invalid_chart_id",
            ) from exc

        return value

    def validate_governorate(
        self: "GovernorateKPICreateUpdateSerializer",
        value: Governorate,
    ) -> Governorate:
        """Validate governorate and enforce max 5 GovernorateKPIs per governorate."""
        # When creating, instance will be None; when updating, exclude self from count.
        instance: GovernorateKPI | None = getattr(self, "instance", None)
        qs = GovernorateKPI.objects.filter(governorate=value)
        if instance is not None:
            qs = qs.exclude(id=instance.id)

        if qs.count() >= 5:
            raise serializers.ValidationError(
                [
                    _(
                        "Maximum number of KPIs for this governorate has been reached "
                        "(5 KPIs per governorate).",
                    ),
                ],
                code="limit_reached",
            )

        return value

    def create(
        self: "GovernorateKPICreateUpdateSerializer",
        validated_data: dict,
    ) -> GovernorateKPI:
        """Create GovernorateKPI and set cached_value from Superset."""
        superset_chart_id = validated_data.get("superset_chart_id")
        if superset_chart_id:
            try:
                value = extract_kpi_value_from_chart(superset_chart_id)
                if value is not None:
                    validated_data["cached_value"] = value
                else:
                    raise serializers.ValidationError(
                        [_("Failed to fetch initial value for KPI chart")],
                        code="invalid",
                    )
            except Exception as exc:  # pragma: no cover - external service
                logger.warning(
                    "Failed to fetch initial value for Governorate KPI chart %s: %s",
                    superset_chart_id,
                    exc,
                )
                raise serializers.ValidationError(
                    [_("Failed to fetch initial value for KPI chart")],
                    code="invalid",
                ) from exc

        request = self.context.get("request")
        if request and hasattr(request, "user") and request.user.is_authenticated:
            validated_data["created_by"] = request.user

        return GovernorateKPI.objects.create(**validated_data)

    def update(  # type: ignore[override]
        self: "GovernorateKPICreateUpdateSerializer",
        instance: GovernorateKPI,
        validated_data: dict,
    ) -> GovernorateKPI:
        """Update GovernorateKPI; re-fetch cached_value if superset_chart_id changed."""
        superset_chart_id = validated_data.get("superset_chart_id")
        if superset_chart_id and superset_chart_id != instance.superset_chart_id:
            try:
                value = extract_kpi_value_from_chart(superset_chart_id)
                if value is not None:
                    instance.cached_value = value
                else:
                    raise serializers.ValidationError(
                        [_("Failed to fetch initial value for KPI chart")],
                        code="invalid",
                    )
            except Exception as exc:  # pragma: no cover - external service
                logger.warning(
                    "Failed to refresh value for Governorate KPI chart %s: %s",
                    superset_chart_id,
                    exc,
                )
                raise serializers.ValidationError(
                    [_("Failed to fetch initial value for KPI chart")],
                    code="invalid",
                ) from exc

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        instance.save()
        return instance
