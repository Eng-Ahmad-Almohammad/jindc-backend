"""Utility functions for workflow app."""

from typing import TYPE_CHECKING

from django.contrib.contenttypes.models import ContentType
from django.db.models import Exists, OuterRef, QuerySet

from workflow.models import ContentWorkflowMapping, Workflow, WorkflowExecutionStatusChoices, WorkflowInstance

if TYPE_CHECKING:
    from django.db import models


def _get_content_type_choice(model_class: type["models.Model"]) -> str | None:
    """Map model class to content type choice string.

    Args:
        model_class: The Django model class

    Returns:
        Content type choice string or None if not mapped
    """
    model_name = model_class.__name__.lower()

    # Direct model name matches
    if model_name == "kpi":
        return "kpi"
    if model_name == "kpiwithtrends":
        return "kpiwithtrends"
    if model_name == "governoratekpi":
        return "governorate_kpi"
    if model_name == "dataset":
        return "dataset"
    if model_name == "dashboard":
        return "dashboard"
    if model_name == "contentnode":
        # ContentNode type is determined by the instance, not the class
        # This function should be called with get_workflow_for_content_node instead
        return None

    return None


def get_workflow_for_content_type_choice(content_type_choice: str) -> Workflow | None:
    """Get the active workflow for a given content type choice.

    Args:
        content_type_choice: The content type choice string (e.g., 'kpi', 'dataset', 'topic')

    Returns:
        The active Workflow instance if a mapping exists, None otherwise
    """
    try:
        mapping = ContentWorkflowMapping.objects.get(
            content_type=content_type_choice,
        )
        return (
            mapping.workflow if mapping.workflow and mapping.workflow.active else None
        )
    except ContentWorkflowMapping.DoesNotExist:
        return None


def get_workflow_for_model(model_class: type["models.Model"]) -> Workflow | None:
    """Get the active workflow for a given model class.

    This is a convenience function that takes a model class and returns
    its associated workflow by looking up the content type choice.

    Args:
        model_class: The Django model class (e.g., KPI, Dataset)

    Returns:
        The active Workflow instance if a mapping exists, None otherwise
    """
    content_type_choice = _get_content_type_choice(model_class)
    if not content_type_choice:
        return None
    return get_workflow_for_content_type_choice(content_type_choice)


def get_workflow_for_content_node(content_node: "models.Model") -> Workflow | None:
    """Get the active workflow for a ContentNode based on its type.

    Args:
        content_node: A ContentNode instance (with type='topic', 'section', or 'folder')

    Returns:
        The active Workflow instance if a mapping exists, None otherwise
    """
    if not hasattr(content_node, "type"):
        return None

    content_type_choice = content_node.type  # 'topic', 'section', or 'folder'
    return get_workflow_for_content_type_choice(content_type_choice)


def get_workflow_instance_for_content(
    model_class: type["models.Model"],
    object_id: str,
    status: str | list[str] | None = None,
) -> WorkflowInstance | None:
    """Get workflow instance for a content object.

    Args:
        model_class: The Django model class (e.g., KPI, Dataset, ContentNode)
        object_id: The ID of the content object (as string)
        status: Optional status filter. Can be a single status string or list of statuses.
                If provided, only returns instances matching the status(es).

    Returns:
        WorkflowInstance if found, None otherwise
    """
    content_type = ContentType.objects.get_for_model(model_class)
    queryset = WorkflowInstance.objects.filter(
        content_type=content_type,
        object_id=str(object_id),
    )

    if status:
        if isinstance(status, str):
            queryset = queryset.filter(status=status)
        else:
            queryset = queryset.filter(status__in=status)

    return queryset.first()


def get_latest_published_versions(
    model_class: type["models.Model"],
    queryset: QuerySet["models.Model"] | None = None,
) -> QuerySet["models.Model"]:
    """Get only the latest published versions of content, excluding older versions.

    This function filters content to show only the most recent published version,
    excluding any older versions that have been superseded by newer published versions.

    Args:
        model_class: The Django model class (e.g., KPI, KPIWithTrends, Dataset)
        queryset: Optional base queryset to filter from. If not provided, uses model_class.objects.all()

    Returns:
        QuerySet containing only the latest published versions

    Requirements:
        The model must have:
        - `is_archived` field (BooleanField)
        - `previous_version` ForeignKey to self
        - `next_versions` related_name from previous_version
    """
    if queryset is None:
        queryset = model_class.objects.all()

    content_type = ContentType.objects.get_for_model(model_class)

    # Get all published content IDs (status=completed)
    published_ids = WorkflowInstance.objects.filter(
        content_type=content_type,
        status=WorkflowExecutionStatusChoices.COMPLETED,
    ).values_list("object_id", flat=True)

    # Base queryset: published content that is not archived
    queryset = queryset.filter(
        id__in=published_ids,
        is_archived=False,
    )

    # Exclude content that has a newer published version
    # A content item has a newer published version if:
    # - It has next_versions (via previous_version FK)
    # - At least one next_version is published (has completed WorkflowInstance)
    # - That next_version is not archived
    newer_published_version_exists = model_class.objects.filter(
        previous_version=OuterRef("pk"),
        is_archived=False,
        id__in=WorkflowInstance.objects.filter(
            content_type=content_type,
            status=WorkflowExecutionStatusChoices.COMPLETED,
        ).values_list("object_id", flat=True),
    )

    queryset = queryset.annotate(
        has_newer_published_version=Exists(newer_published_version_exists),
    ).filter(has_newer_published_version=False)

    return queryset


def filter_queryset_by_workflow_status(
    model_class: type["models.Model"],
    queryset: QuerySet["models.Model"],
    value: str,
) -> QuerySet["models.Model"]:
    """Filter a queryset by workflow status.

    This is a reusable function that can be used in Django FilterSet classes
    to filter content by workflow status. It works with any model that has
    associated WorkflowInstance records.

    Supported status values:
    - 'published': Content with completed workflow (status=completed)
    - 'draft': Content not submitted yet OR returned to submitter (workflow status=draft)
    - 'submitted': Content that have been submitted but not yet claimed (workflow status=submitted)
    - 'under_review': Content with active or paused workflow (status=active or paused)
    - 'rejected': Content with cancelled workflow (status=cancelled)

    Args:
        model_class: The Django model class (e.g., KPI, KPIWithTrends, Dataset)
        queryset: The queryset to filter
        value: The status value string (case-insensitive)

    Returns:
        Filtered QuerySet based on workflow status
    """
    if not value:
        return queryset

    content_type = ContentType.objects.get_for_model(model_class)
    status_value = value.lower()

    if status_value == "published":
        # Get only latest published versions (excludes older versions)
        return get_latest_published_versions(model_class, queryset)

    elif status_value == "draft":
        # Get content that are:
        # 1) not submitted yet (no workflow instance), or
        # 2) returned to submitter (workflow status=draft)
        all_content_ids = queryset.values_list("id", flat=True)
        content_with_workflow = WorkflowInstance.objects.filter(
            content_type=content_type,
        ).values_list("object_id", flat=True)
        content_without_workflow = {str(cid) for cid in all_content_ids} - {
            str(wid) for wid in content_with_workflow
        }
        returned_content_ids = WorkflowInstance.objects.filter(
            content_type=content_type,
            status=WorkflowExecutionStatusChoices.DRAFT,
        ).values_list("object_id", flat=True)
        return queryset.filter(
            id__in=(
                set(content_without_workflow)
                | {str(cid) for cid in returned_content_ids}
            ),
        )

    elif status_value == "submitted":
        # Get content IDs with submitted workflow instances (awaiting claim)
        submitted_content_ids = WorkflowInstance.objects.filter(
            content_type=content_type,
            status=WorkflowExecutionStatusChoices.SUBMITTED,
        ).values_list("object_id", flat=True)
        return queryset.filter(id__in=submitted_content_ids)

    elif status_value == "under_review":
        # Get content IDs with active or paused workflow instances
        review_content_ids = WorkflowInstance.objects.filter(
            content_type=content_type,
            status__in=[
                WorkflowExecutionStatusChoices.ACTIVE,
                WorkflowExecutionStatusChoices.PAUSED,
            ],
        ).values_list("object_id", flat=True)
        return queryset.filter(id__in=review_content_ids)

    elif status_value == "rejected":
        # Get content IDs with cancelled workflow instances (rejected)
        rejected_content_ids = WorkflowInstance.objects.filter(
            content_type=content_type,
            status=WorkflowExecutionStatusChoices.CANCELLED,
        ).values_list("object_id", flat=True)
        return queryset.filter(id__in=rejected_content_ids)

    # Invalid status value, return empty queryset
    return queryset.none()
