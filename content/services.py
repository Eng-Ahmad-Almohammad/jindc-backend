"""Service layer for topic follow notifications."""

from __future__ import annotations

from typing import Any

from django.contrib.contenttypes.models import ContentType

from content.models import ContentNode
from identity.models import User


def get_topic_followers(topic: ContentNode) -> list[User]:
    """Get all users following a topic.

    Args:
        topic: ContentNode with type="topic"

    Returns:
        List of User objects following the topic
    """
    if topic.type != "topic":
        return []

    return list(
        User.objects.filter(
            topic_follows__topic=topic,
        ).distinct(),
    )


def get_root_topic_for_content_node(node: ContentNode) -> ContentNode | None:
    """Get the root topic for a content node.

    Helper function that reuses the model method.

    Args:
        node: ContentNode (topic, section, or folder)

    Returns:
        Root topic ContentNode or None
    """
    return node.get_root_topic()


def _get_topics_for_content_node(node: ContentNode) -> set[ContentNode]:
    """Get topics for ContentNode (topic, section, or folder)."""
    topics: set[ContentNode] = set()
    root_topic = node.get_root_topic()
    if root_topic:
        topics.add(root_topic)
    return topics


def _get_topics_for_dataset(dataset: Any) -> set[ContentNode]:
    """Get topics for Dataset (linked to folder)."""
    from superset_integration.models import Dataset

    topics: set[ContentNode] = set()
    if isinstance(dataset, Dataset) and dataset.node:
        root_topic = dataset.node.get_root_topic()
        if root_topic:
            topics.add(root_topic)
    return topics


def _get_topics_for_kpi(kpi: Any) -> set[ContentNode]:
    """Get topics for KPI via placements."""
    from kpi.models import KPI, KPIPlacement

    topics: set[ContentNode] = set()
    if not isinstance(kpi, KPI):
        return topics

    contentnode_ct = ContentType.objects.get_for_model(ContentNode)
    placements = KPIPlacement.objects.filter(
        kpi=kpi,
        content_type=contentnode_ct,
    )

    for placement in placements:
        # GenericForeignKey is accessed directly, Django will fetch it
        entity = placement.entity
        if isinstance(entity, ContentNode):
            root_topic = entity.get_root_topic()
            if root_topic:
                topics.add(root_topic)
    return topics


def _get_topics_for_kpi_with_trends(kpi_with_trends: Any) -> set[ContentNode]:
    """Get topics for KPIWithTrends via placements with special logic."""
    from content.models import Governorate, MainPage
    from kpi.models import KPIWithTrends, KPIWithTrendsPlacement

    topics: set[ContentNode] = set()
    if not isinstance(kpi_with_trends, KPIWithTrends):
        return topics

    mainpage_ct = ContentType.objects.get_for_model(MainPage)
    governorate_ct = ContentType.objects.get_for_model(Governorate)
    contentnode_ct = ContentType.objects.get_for_model(ContentNode)

    placements = KPIWithTrendsPlacement.objects.filter(
        kpi_with_trends=kpi_with_trends,
    ).select_related("topic")

    for placement in placements:
        # If place is MainPage or Governorate: placement.topic must be a topic
        if placement.content_type_id in (mainpage_ct.id, governorate_ct.id):
            if placement.topic.type == "topic":
                topics.add(placement.topic)

        # If place is Topic detail page: object_id contains the topic ID directly
        elif placement.content_type_id == contentnode_ct.id:
            try:
                topic = ContentNode.objects.get(
                    id=placement.object_id,
                    type="topic",
                )
                topics.add(topic)
            except ContentNode.DoesNotExist:
                pass

    return topics


def _get_topics_for_dashboard(dashboard: Any) -> set[ContentNode]:
    """Get topics for Dashboard via GenericForeignKey."""
    from superset_integration.models import Dashboard

    topics: set[ContentNode] = set()
    if isinstance(dashboard, Dashboard) and isinstance(dashboard.entity, ContentNode):
        root_topic = dashboard.entity.get_root_topic()
        if root_topic:
            topics.add(root_topic)
    return topics


def _get_topics_for_calendar_event(event: Any) -> set[ContentNode]:
    """Get topics for CalendarEvent (direct topic reference)."""
    from calendar_events.models import CalendarEvent

    topics: set[ContentNode] = set()
    if isinstance(event, CalendarEvent) and event.topic and event.topic.type == "topic":
        topics.add(event.topic)
    return topics


def get_impacted_topics_for_publish(content_object: Any) -> set[ContentNode]:
    """Resolve which topics are impacted when a content object is published.

    Handles different content types:
    - ContentNode: topic/section/folder -> find root topic
    - Dataset: folder -> find root topic (only if linked to folder)
    - KPI: placements -> ContentNode -> root topic
    - KPIWithTrends: placements -> topic (with special logic for place types)
    - Dashboard: entity -> ContentNode -> root topic
    - CalendarEvent: topic -> direct reference

    Args:
        content_object: The published content object

    Returns:
        Set of ContentNode topics that should be notified
    """
    from calendar_events.models import CalendarEvent
    from kpi.models import KPI, KPIWithTrends
    from superset_integration.models import Dashboard, Dataset

    if isinstance(content_object, ContentNode):
        return _get_topics_for_content_node(content_object)
    if isinstance(content_object, Dataset):
        return _get_topics_for_dataset(content_object)
    if isinstance(content_object, KPI):
        return _get_topics_for_kpi(content_object)
    if isinstance(content_object, KPIWithTrends):
        return _get_topics_for_kpi_with_trends(content_object)
    if isinstance(content_object, Dashboard):
        return _get_topics_for_dashboard(content_object)
    if isinstance(content_object, CalendarEvent):
        return _get_topics_for_calendar_event(content_object)

    return set()


def resolve_notification_type_for_content(content_object: Any) -> str:
    """Resolve notification type based on content object type.

    Args:
        content_object: The published content object

    Returns:
        Notification type string
    """
    from calendar_events.models import CalendarEvent
    from kpi.models import KPI, KPIWithTrends
    from notifications.models import NotificationType
    from superset_integration.models import Dashboard, Dataset

    if isinstance(content_object, ContentNode):
        if content_object.type == "topic":
            return NotificationType.TOPIC_UPDATED
        elif content_object.type == "section":
            return NotificationType.TOPIC_SECTION_UPDATED
        elif content_object.type == "folder":
            return NotificationType.TOPIC_FOLDER_UPDATED

    elif isinstance(content_object, Dataset):
        return NotificationType.TOPIC_DATASET_UPDATED

    elif isinstance(content_object, KPI):
        return NotificationType.TOPIC_KPI_UPDATED

    elif isinstance(content_object, KPIWithTrends):
        return NotificationType.TOPIC_KPI_TRENDS_UPDATED

    elif isinstance(content_object, Dashboard):
        return NotificationType.TOPIC_DASHBOARD_UPDATED

    elif isinstance(content_object, CalendarEvent):
        return NotificationType.TOPIC_CALENDAR_EVENT_UPDATED

    # Fallback (should not happen)
    return NotificationType.TOPIC_UPDATED
