"""Serializers for kpi app models."""

import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional

from django.contrib.contenttypes.models import ContentType
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from content.models import ContentNode, Governorate, MainPage
from kpi.models import KPI, KPIPlacement
from superset_integration.superset_client import SupersetClientManager

logger = logging.getLogger(__name__)


def _extract_value_from_chart_data(data: Dict[str, Any]) -> Optional[Any]:
    """Extract numeric value from Superset chart data response.

    Handles different response structures for big number charts:
    - Option 1: {"result": [{"data": [{"key": value}], ...}], ...}
    - Option 2: {"result": [{"data": value, ...}], ...}
    - Option 3: {"result": [{"value": value, ...}], ...}

    Args:
        data: Chart data response from Superset API

    Returns:
        Extracted numeric value, or None if extraction fails
    """
    result = data.get("result", [])
    if not result or len(result) == 0:
        return None

    query_result = result[0]

    # Check for data array
    data_array = query_result.get("data")
    if data_array is not None:
        if isinstance(data_array, list) and len(data_array) > 0:
            # data_array[0] is a dict, get the first value
            first_item = data_array[0]
            if isinstance(first_item, dict) and first_item:
                # Convert dict_values to list to get first value
                return list(first_item.values())[0]
            return first_item
        elif not isinstance(data_array, list):
            return data_array

    return None


def _extract_kpi_value_from_chart(
    superset_chart_id: str,
) -> Optional[Any]:
    """Extract KPI value from Superset chart data.

    Fetches chart details to get query_context, then uses it to fetch chart data.
    Returns the numeric value from the chart data, or None if extraction fails.
    """
    try:
        chart_id = int(superset_chart_id)

        # Get chart details to retrieve query_context
        chart_details = SupersetClientManager.get_chart_by_id(chart_id)
        query_context_str = chart_details.get("query_context")
        if not query_context_str:
            logger.warning(
                "No query_context found for chart %s",
                superset_chart_id,
            )
            return None

        # Parse query_context from JSON string
        try:
            query_context = (
                json.loads(query_context_str)
                if isinstance(query_context_str, str)
                else query_context_str
            )
        except (json.JSONDecodeError, TypeError) as exc:
            logger.warning(
                "Failed to parse query_context for chart %s: %s",
                superset_chart_id,
                exc,
            )
            return None

        # Fetch chart data using query_context
        data = SupersetClientManager.get_chart_data(query_context)

        # Extract value from chart data response
        return _extract_value_from_chart_data(data)

    except Exception as exc:  # pragma: no cover - relies on external service
        logger.warning(
            "Failed to fetch KPI value from Superset for chart %s: %s",
            superset_chart_id,
            exc,
        )
        return None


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
            "icon",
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
            "last_snapshot_date",
            "icon",
            "unit_en",
            "unit_ar",
            "placements_count",
            "placements",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "current_value"]

    def get_placements_count(self: "KPIAdminListSerializer", obj: KPI) -> int:
        """Get count of placements for this KPI."""
        return obj.placements.count()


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
            "last_snapshot_date",
            "icon",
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
            "last_snapshot_date",
            "icon",
            "unit_en",
            "unit_ar",
            "placements",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "current_value",
            "last_snapshot_date",
        ]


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
                {"id": [_(f"Entity ID is required when place='{place}'")]},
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
            "icon",
            "unit_en",
            "unit_ar",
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
            if "big" not in viz_type.lower():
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
                value = _extract_kpi_value_from_chart(superset_chart_id)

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
        help_text=(
            "If true: Move current_value → previous_value, then fetch new from Superset → current_value. "
            "If false: Only fetch new from Superset → current_value (previous_value unchanged)."
        ),
    )
