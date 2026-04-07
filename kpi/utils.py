"""Utility functions for KPI app."""

import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional

from django.contrib.contenttypes.models import ContentType
from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import ValidationError

from content.models import ContentNode, Governorate, MainPage
from kpi.models import KPIWithTrendsPlacement
from superset_integration.superset_client import SupersetClientManager

logger = logging.getLogger(__name__)


def extract_value_from_chart_data(data: Dict[str, Any]) -> Optional[Any]:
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


def extract_kpi_value_from_chart(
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
        return extract_value_from_chart_data(data)

    except Exception as exc:  # pragma: no cover - relies on external service
        logger.warning(
            "Failed to fetch KPI value from Superset for chart %s: %s",
            superset_chart_id,
            exc,
        )
        return None


def find_date_key(point: Dict[str, Any]) -> Optional[str]:
    """Find the date/timestamp key in a data point."""
    # Prefer explicit temporal dimensions first.
    preferred_keys = (
        "__timestamp",
        "timestamp",
        "year",
        "month",
        "quarter",
        "week",
        "day",
        "date",
        "time",
    )
    lowered_to_original = {key.lower(): key for key in point.keys()}
    for preferred in preferred_keys:
        if preferred in lowered_to_original:
            return lowered_to_original[preferred]

    # Fallback to fuzzy matching for custom temporal column names.
    for key in point.keys():
        lowered = key.lower()
        if any(keyword in lowered for keyword in preferred_keys):
            return key
    return None


def find_value_key(point: Dict[str, Any], date_key: Optional[str]) -> Optional[str]:
    """Find the value key in a data point."""
    # First try: look for non-timestamp, non-metadata fields
    for key in point.keys():
        if key != date_key and not key.startswith("__"):
            try:
                float(point[key])
                return key
            except (ValueError, TypeError):
                continue

    # Second try: any numeric field
    for key, val in point.items():
        if key != date_key:
            try:
                float(val)
                return key
            except (ValueError, TypeError):
                continue

    return None


def convert_timestamp_to_seconds(timestamp: float) -> float:
    """Convert Unix timestamp to seconds, handling milliseconds.

    If absolute timestamp > 1e10, assumes it's in milliseconds and converts to seconds.
    Unix timestamp in seconds for year 2000 is ~946M, year 2100 is ~4.1B.
    Timestamps with absolute value > 1e10 (10 billion) are likely milliseconds.
    """
    if abs(timestamp) > 1e10:
        return timestamp / 1000.0
    return timestamp


def format_date(date_value: Any) -> str:
    """Format a date value to YYYY-MM-DD string.

    Handles multiple date formats:
    - Unix timestamp in seconds (integer or float)
    - Unix timestamp in milliseconds (integer or float > 1e10)
    - ISO format strings (e.g., "2024-01-01T00:00:00Z")
    - Other string formats
    """
    # Handle Unix timestamp (integer or float)
    if isinstance(date_value, (int, float)):
        try:
            timestamp_seconds = convert_timestamp_to_seconds(date_value)
            parsed_date = datetime.fromtimestamp(timestamp_seconds)
            return parsed_date.strftime("%Y-%m-%d")
        except (ValueError, OSError) as exc:
            logger.warning(
                "Failed to format Unix timestamp %s to YYYY-MM-DD: %s",
                date_value,
                exc,
            )
            return str(date_value)

    # Handle string formats
    if isinstance(date_value, str):
        # Try ISO format first
        try:
            parsed_date = datetime.fromisoformat(
                date_value.replace("Z", "+00:00"),
            )
            return parsed_date.strftime("%Y-%m-%d")
        except (ValueError, AttributeError):
            # If ISO parsing fails, try Unix timestamp as string
            try:
                timestamp = float(date_value)
                timestamp_seconds = convert_timestamp_to_seconds(timestamp)
                parsed_date = datetime.fromtimestamp(timestamp_seconds)
                return parsed_date.strftime("%Y-%m-%d")
            except (ValueError, OSError):
                return date_value

    # For other types, convert to string
    return str(date_value)


def extract_year_from_date(date_str: str) -> str:
    """Extract year from a date string."""
    try:
        parsed_date = datetime.strptime(date_str, "%Y-%m-%d")
        return str(parsed_date.year)
    except (ValueError, AttributeError):
        # Try to extract year from string
        if len(date_str) >= 4:
            return date_str[:4]
    return ""


def parse_query_context(
    chart_details: Dict[str, Any],
    superset_chart_id: str,
) -> Optional[Dict[str, Any]]:
    """Parse query_context from chart details."""
    query_context_str = chart_details.get("query_context")
    if not query_context_str:
        logger.warning(
            "No query_context found for chart %s",
            superset_chart_id,
        )
        return None

    try:
        return (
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


def extract_trend_points_from_data(data: Dict[str, Any]) -> list[Dict[str, str]]:
    """Extract trend points from chart data response."""
    result = data.get("result", [])
    if not result or len(result) == 0:
        return []

    query_result = result[0]
    data_array = query_result.get("data", [])

    if not isinstance(data_array, list) or len(data_array) == 0:
        return []

    trend_points = []
    for point in data_array:
        if not isinstance(point, dict):
            continue

        date_key = find_date_key(point)
        value_key = find_value_key(point, date_key)
        if date_key and value_key:
            date_value = point[date_key]
            value = point[value_key]

            formatted_date = format_date(date_value)
            trend_points.append(
                {
                    "date": formatted_date,
                    "value": str(value),
                },
            )

    return trend_points


def extract_trend_data_from_chart(
    superset_chart_id: str,
) -> Optional[Dict[str, Any]]:
    """Extract time series trend data from Superset big number with trend chart.

    Fetches chart details to get query_context, then uses it to fetch chart data.
    Returns a dictionary with:
    - current_value: The last value in the time series (big number)
    - year: Year extracted from the last data point
    - trend_points: List of time series data points [{"date": "...", "value": "..."}, ...]
    - previous_value: The second-to-last value (for comparison)

    Args:
        superset_chart_id: Superset chart ID (string)

    Returns:
        Dictionary with trend data, or None if extraction fails
    """
    try:
        chart_id = int(superset_chart_id)

        # Get chart details to retrieve query_context
        chart_details = SupersetClientManager.get_chart_by_id(chart_id)
        query_context = parse_query_context(chart_details, superset_chart_id)
        if not query_context:
            return None

        # Fetch chart data using query_context
        data = SupersetClientManager.get_chart_data(query_context)
        # Extract time series points
        trend_points = extract_trend_points_from_data(data)
        if not trend_points:
            return None

        # Sort by date to ensure chronological order
        trend_points.sort(key=lambda x: x["date"])

        # Extract current value (last point) and previous value
        current_value = trend_points[-1]["value"]
        previous_value = trend_points[-2]["value"] if len(trend_points) > 1 else None

        # Extract year from last point's date
        last_date = trend_points[-1]["date"]
        year = extract_year_from_date(last_date)

        return {
            "current_value": current_value,
            "previous_value": previous_value,
            "year": year,
            "trend_points": trend_points,
        }

    except Exception as exc:  # pragma: no cover - relies on external service
        logger.warning(
            "Failed to fetch trend data from Superset for chart %s: %s",
            superset_chart_id,
            exc,
        )
        return None


def update_kpi_with_trends_cache(
    kpi_with_trends: Any,  # KPIWithTrends instance
    trend_data: Dict[str, Any],
) -> bool:
    """Update KPI With Trends cache with trend data from Superset.

    This helper function extracts data from trend_data dictionary and updates
    the cached fields in the database. It should be called whenever we fetch
    fresh data from Superset to keep the cache up to date.

    Args:
        kpi_with_trends: KPIWithTrends instance to update
        trend_data: Dictionary with trend data from extract_trend_data_from_chart()
                    Expected keys: current_value, year, trend_points, previous_value

    Returns:
        True if cache was updated successfully, False otherwise

    Note:
        This function uses database transaction to ensure atomicity.
        It does not save the instance - caller must call save() if needed.
    """
    from decimal import Decimal

    from django.db import transaction
    from django.utils import timezone

    try:
        # Extract data
        current_value = trend_data.get("current_value")
        year = trend_data.get("year")
        trend_points = trend_data.get("trend_points", [])
        previous_value = trend_data.get("previous_value")

        if current_value is None:
            logger.warning(
                "Cannot update cache for KPI With Trends %s: current_value is None",
                kpi_with_trends.id,
            )
            return False

        # Limit trend points to max_cached_trend_points
        max_points = kpi_with_trends.max_cached_trend_points or 10
        if len(trend_points) > max_points:
            trend_points = trend_points[-max_points:]

        # Determine trend color based on previous value comparison
        trend_color = kpi_with_trends.cached_trend_color or "#10b981"
        if previous_value is not None:
            try:
                current_decimal = Decimal(str(current_value))
                previous_decimal = Decimal(str(previous_value))
                if current_decimal >= previous_decimal:
                    trend_color = kpi_with_trends.positive_change_color
                else:
                    trend_color = kpi_with_trends.negative_change_color
            except (ValueError, TypeError):
                # If conversion fails, use default color
                pass

        # Update KPI With Trends cache with transaction
        with transaction.atomic():
            kpi_with_trends.cached_value = Decimal(str(current_value))
            kpi_with_trends.cached_year = year or ""
            kpi_with_trends.cached_trend_points = trend_points
            kpi_with_trends.cached_trend_color = trend_color
            kpi_with_trends.last_cached_at = timezone.now()
            kpi_with_trends.save()

        logger.debug(
            "Updated cache for KPI With Trends %s: value=%s, year=%s, points=%d",
            kpi_with_trends.id,
            current_value,
            year,
            len(trend_points),
        )

        return True

    except Exception as exc:
        logger.exception(
            "Failed to update cache for KPI With Trends %s: %s",
            kpi_with_trends.id,
            exc,
        )
        return False


def validate_place_params(
    place: str | None,
    place_id: str | None,
    gov_code: str | None = None,
) -> tuple[str, str | None, str | None]:
    """Validate place, place_id, and gov_code parameters for KPI With Trends public endpoints.

    Business Rules:
    - Main Page and Governorate: Only accept topics (type="topic")
    - Topic detail pages: Only accept sections (type="section") where parent is the topic

    Args:
        place: Place type ("main", "gov", or "topic")
        place_id: Governorate ID or Topic ContentNode ID
            - Required if place="gov" (and gov_code is not provided)
            - Required if place="topic"
        gov_code: Governorate code (optional, alternative to place_id when place="gov")

    Returns:
        Tuple of (validated_place, validated_place_id, validated_gov_code)

    Raises:
        ValidationError: If place, place_id, or gov_code is invalid
    """
    if not place:
        raise ValidationError(
            {
                "place": [
                    _("This field is required."),
                ],
            },
            code="required",
        )

    if place not in ["main", "gov", "topic"]:
        raise ValidationError(
            {
                "place": [
                    _("Must be one of: main, gov, topic"),
                ],
            },
            code="invalid_choice",
        )

    if place == "gov" and not place_id and not gov_code:
        raise ValidationError(
            {
                "place_id": [
                    _("place_id or gov_code is required when place='gov'"),
                ],
            },
            code="required",
        )

    if place == "gov" and place_id and gov_code:
        raise ValidationError(
            {
                "place_id": [
                    _(
                        "Cannot provide both place_id and gov_code. Use one or the other.",
                    ),
                ],
            },
            code="invalid",
        )

    if place == "topic" and not place_id:
        raise ValidationError(
            {
                "place_id": [
                    _("place_id is required when place='topic'"),
                ],
            },
            code="required",
        )

    if place == "topic" and place_id:
        # Validate that place_id is a topic ContentNode
        try:
            ContentNode.objects.get(id=place_id, type="topic")
        except ContentNode.DoesNotExist:
            raise ValidationError(
                {
                    "place_id": [
                        _(
                            "Topic with id '%(place_id)s' not found. "
                            "place_id must be a topic ContentNode when place='topic'",
                        )
                        % {"place_id": place_id},
                    ],
                },
                code="not_found",
            )

    return place, place_id, gov_code


def _get_topic_if_provided(topic_id: str | None) -> ContentNode | None:
    """Get topic or section entity if topic_id is provided.

    Args:
        topic_id: Optional topic or section ID

    Returns:
        Topic or Section ContentNode or None

    Raises:
        ValidationError: If topic/section is not found
    """
    if not topic_id:
        return None

    try:
        return ContentNode.objects.get(
            id=topic_id,
            type__in=["topic", "section"],
        )
    except ContentNode.DoesNotExist:
        raise ValidationError(
            {
                "topic_id": [
                    _(
                        "ContentNode (topic or section) with id '%(topic_id)s' not found",
                    )
                    % {"topic_id": topic_id},
                ],
            },
            code="not_found",
        )


def _get_main_page_placements(
    topic: ContentNode | None,
) -> Any:
    """Get placements queryset for main page.

    Business rule: Main Page only has topics (type="topic")

    Args:
        topic: Optional topic to filter by (must be type="topic")

    Returns:
        Queryset of KPIWithTrendsPlacement objects
    """
    mainpage_ct = ContentType.objects.get_for_model(MainPage)
    main_page = MainPage.objects.first()
    if not main_page:
        return KPIWithTrendsPlacement.objects.none()

    queryset = KPIWithTrendsPlacement.objects.filter(
        content_type=mainpage_ct,
        object_id=str(main_page.id),
        topic__type="topic",  # Business rule: Main Page only has topics
    )

    if topic:
        queryset = queryset.filter(topic=topic).select_related("kpi_with_trends")
    else:
        queryset = queryset.select_related("topic")

    return queryset


def _get_governorate_placements(
    place_id: str | None,
    topic: ContentNode | None,
    gov_code: str | None = None,
) -> Any:
    """Get placements queryset for governorate.

    Business rule: Governorate only has topics (type="topic")

    Args:
        place_id: Governorate ID (optional if gov_code is provided)
        topic: Optional topic to filter by (must be type="topic")
        gov_code: Governorate code (optional, alternative to place_id)

    Returns:
        Queryset of KPIWithTrendsPlacement objects

    Raises:
        ValidationError: If governorate is not found
    """
    gov_ct = ContentType.objects.get_for_model(Governorate)

    # Get governorate by ID or code
    if gov_code:
        try:
            governorate = Governorate.objects.get(code=gov_code)
        except Governorate.DoesNotExist:
            raise ValidationError(
                {
                    "gov_code": [
                        _("Governorate with code '%(gov_code)s' not found")
                        % {"gov_code": gov_code},
                    ],
                },
                code="not_found",
            )
    elif place_id:
        try:
            governorate = Governorate.objects.get(id=place_id)
        except Governorate.DoesNotExist:
            raise ValidationError(
                {
                    "place_id": [
                        _("Governorate with id '%(place_id)s' not found")
                        % {"place_id": place_id},
                    ],
                },
                code="not_found",
            )
    else:
        raise ValidationError(
            {
                "place_id": [
                    _("Either place_id or gov_code is required when place='gov'"),
                ],
            },
            code="required",
        )

    queryset = KPIWithTrendsPlacement.objects.filter(
        content_type=gov_ct,
        object_id=str(governorate.id),
        topic__type="topic",  # Business rule: Governorate only has topics
    )

    if topic:
        queryset = queryset.filter(topic=topic).select_related("kpi_with_trends")
    else:
        queryset = queryset.select_related("topic")

    return queryset


def _get_topic_placements(
    place_id: str,
    topic: ContentNode | None,
) -> Any:
    """Get placements queryset for topic detail page.

    Business rule: Topic detail pages only have sections (type="section") where parent is the topic

    Args:
        place_id: Topic ContentNode ID (required)
        topic: Optional section to filter by (must be type="section" and parent must be place_id)

    Returns:
        Queryset of KPIWithTrendsPlacement objects

    Raises:
        ValidationError: If topic is not found
    """
    # Validate that place_id is a topic
    try:
        topic_node = ContentNode.objects.get(id=place_id, type="topic")
    except ContentNode.DoesNotExist:
        raise ValidationError(
            {
                "place_id": [
                    _("Topic with id '%(place_id)s' not found")
                    % {"place_id": place_id},
                ],
            },
            code="not_found",
        )

    contentnode_ct = ContentType.objects.get_for_model(ContentNode)

    queryset = KPIWithTrendsPlacement.objects.filter(
        content_type=contentnode_ct,
        object_id=place_id,
        topic__type="section",  # Business rule: Topic detail pages only have sections
        topic__parent_id=topic_node.id,  # Business rule: Section's parent must be the topic
    )

    if topic:
        queryset = queryset.filter(topic=topic).select_related("kpi_with_trends")
    else:
        queryset = queryset.select_related("topic")

    return queryset


def get_placements_queryset(
    place: str,
    place_id: str | None,
    topic_id: str | None = None,
    gov_code: str | None = None,
) -> Any:
    """Get KPI With Trends placements queryset based on place and optional topic.

    Business Rules:
    - Main Page and Governorate: Only returns placements with topics (type="topic")
    - Topic detail pages: Only returns placements with sections (type="section") where parent is the topic

    Args:
        place: Place type ("main", "gov", or "topic")
        place_id: Governorate ID or Topic ContentNode ID
            - Required if place="gov" (and gov_code is not provided)
            - Required if place="topic"
        topic_id: Optional topic or section ID to filter placements
            - For 'main' and 'gov': must be a topic (type="topic")
            - For 'topic': must be a section (type="section") where parent is the topic
        gov_code: Governorate code (optional, alternative to place_id when place="gov")

    Returns:
        Queryset of KPIWithTrendsPlacement objects

    Raises:
        ValidationError: If governorate, topic, or section is not found
    """
    topic = _get_topic_if_provided(topic_id)

    if place == "main":
        return _get_main_page_placements(topic)
    elif place == "gov":
        if not place_id and not gov_code:
            raise ValidationError(
                {
                    "place_id": [
                        _("place_id or gov_code is required when place='gov'"),
                    ],
                },
                code="required",
            )
        return _get_governorate_placements(place_id, topic, gov_code)
    elif place == "topic":
        if not place_id:
            raise ValidationError(
                {
                    "place_id": [
                        _("place_id is required when place='topic'"),
                    ],
                },
                code="required",
            )
        return _get_topic_placements(place_id, topic)

    return KPIWithTrendsPlacement.objects.none()
