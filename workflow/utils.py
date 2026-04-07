"""Utility functions for workflow app."""

from datetime import date, datetime, timedelta

from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.db.models import Exists, OuterRef, QuerySet

from workflow.models import ContentWorkflowMapping, Workflow, WorkflowExecutionStatusChoices, WorkflowInstance


def business_days_between(
    start: date | datetime,
    end: date | datetime,
    exclude_weekdays: tuple[int, ...] = (4, 5),
) -> int:
    """Count elapsed business days from *start* to *end* (date-only).

    Counts each calendar day strictly after *start*'s date up to and including *end*'s
    date that is not in *exclude_weekdays*. Same calendar day as *start* contributes 0.

    Args:
        start: Start date/datetime (time of day is ignored; only the date matters).
        end: End date/datetime (inclusive date boundary).
        exclude_weekdays: Weekday numbers to skip (0=Mon … 6=Sun).
                          Default (4, 5) excludes Friday and Saturday.

    Returns:
        Non-negative count of business days elapsed for deadline checks.
    """
    start_date = start.date() if isinstance(start, datetime) else start
    end_date = end.date() if isinstance(end, datetime) else end

    if end_date <= start_date:
        return 0

    count = 0
    current = start_date + timedelta(days=1)
    while current <= end_date:
        if current.weekday() not in exclude_weekdays:
            count += 1
        current += timedelta(days=1)
    return count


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
    if model_name == "researcherapplication":
        return "researcher_application"
    if model_name == "requestdataapplication":
        return "request_data_application"
    if model_name == "externalentityexcelapplication":
        return "external_entity_excel_application"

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


def get_all_versions_in_chain(content_object: "models.Model") -> set[str]:
    """Return all version IDs that belong to the same logical content chain."""
    object_id = getattr(content_object, "id", None)
    if not object_id:
        return set()

    if not hasattr(content_object, "previous_version_id"):
        return {str(object_id)}

    root = content_object
    visited_backward: set[str] = set()

    while getattr(root, "previous_version_id", None):
        root_id = str(getattr(root, "id", ""))
        if root_id in visited_backward:
            break
        visited_backward.add(root_id)
        previous_version = getattr(root, "previous_version", None)
        if previous_version is None:
            break
        root = previous_version

    version_ids: set[str] = set()
    stack: list["models.Model"] = [root]

    while stack:
        current = stack.pop()
        current_id = str(getattr(current, "id", ""))
        if not current_id or current_id in version_ids:
            continue

        version_ids.add(current_id)
        next_versions_manager = getattr(current, "next_versions", None)
        if next_versions_manager is not None:
            stack.extend(list(next_versions_manager.all()))

    return version_ids or {str(object_id)}


def has_newer_unarchived_version_in_chain(
    content_object: "models.Model",
) -> bool:
    """Return True if there is any newer, non-archived version in the same chain.

    This is used to enforce linear evolution rules for versioned content:
    - Prevents deleting or editing an older published version when a newer
      draft (or otherwise unarchived) version already exists.
    - Works for any model that has `version_number`, `is_archived`, and
      participates in the `previous_version` / `next_versions` chain.
    """
    # Only applies to versioned models with version_number and is_archived
    if not hasattr(content_object, "version_number") or not hasattr(
        content_object,
        "is_archived",
    ):
        return False

    version_ids = get_all_versions_in_chain(content_object)
    if not version_ids:
        return False

    model_class: type["models.Model"] = content_object.__class__
    current_version_number = getattr(content_object, "version_number", 0)

    return model_class.objects.filter(
        id__in=version_ids,
        is_archived=False,
        version_number__gt=current_version_number,
    ).exists()


def check_active_workflow_in_version_chain(
    content_object: "models.Model",
    exclude_instance_id: str | None = None,
) -> WorkflowInstance | None:
    """Return blocking workflow instance if any version in chain is under review."""
    version_ids = get_all_versions_in_chain(content_object)
    if not version_ids:
        return None

    content_type = ContentType.objects.get_for_model(content_object.__class__)
    active_statuses = [
        WorkflowExecutionStatusChoices.SUBMITTED,
        WorkflowExecutionStatusChoices.ACTIVE,
        WorkflowExecutionStatusChoices.PAUSED,
    ]

    queryset = WorkflowInstance.objects.filter(
        content_type=content_type,
        object_id__in=version_ids,
        status__in=active_statuses,
    ).select_related("assigned_to", "submitted_by")

    if exclude_instance_id:
        queryset = queryset.exclude(id=exclude_instance_id)

    return queryset.order_by("-submitted_at", "-created_at").first()


def check_active_workflow_in_children(
    content_node: "models.Model",
) -> WorkflowInstance | None:
    """Return blocking workflow instance if any child ContentNode is under review.

    Recursively checks all descendants (children, grandchildren, etc.) to see if
    any are in SUBMITTED, ACTIVE, or PAUSED status. Also checks all versions in
    each child's version chain.

    Args:
        content_node: The ContentNode to check children for

    Returns:
        WorkflowInstance if any child is under review, None otherwise
    """
    from content.models import ContentNode

    if not isinstance(content_node, ContentNode):
        return None

    # Get all direct children
    children = ContentNode.objects.filter(parent=content_node)
    if not children.exists():
        return None

    content_type = ContentType.objects.get_for_model(ContentNode)
    active_statuses = [
        WorkflowExecutionStatusChoices.SUBMITTED,
        WorkflowExecutionStatusChoices.ACTIVE,
        WorkflowExecutionStatusChoices.PAUSED,
    ]

    # Check all versions of all direct children
    all_child_version_ids: set[str] = set()
    for child in children:
        # Get all versions in this child's version chain
        child_version_ids = get_all_versions_in_chain(child)
        all_child_version_ids.update(child_version_ids)

    if all_child_version_ids:
        blocking_instance = (
            WorkflowInstance.objects.filter(
                content_type=content_type,
                object_id__in=all_child_version_ids,
                status__in=active_statuses,
            )
            .select_related("assigned_to", "submitted_by")
            .order_by(
                "-submitted_at",
                "-created_at",
            )
            .first()
        )

        if blocking_instance:
            return blocking_instance

    # Recursively check grandchildren and deeper descendants
    for child in children:
        descendant_blocking = check_active_workflow_in_children(child)
        if descendant_blocking:
            return descendant_blocking

    return None


def get_content_node_subtree_ids(content_node: "models.Model") -> set[str]:
    """Return this ContentNode id and all descendant ContentNode ids (BFS).

    Used to find datasets, dashboards, and KPI placements tied anywhere under
    a topic, section, or folder.
    """
    from content.models import ContentNode

    if not isinstance(content_node, ContentNode):
        return set()

    ids: set[str] = {str(content_node.id)}
    queue: list[ContentNode] = [content_node]
    while queue:
        node = queue.pop()
        for child in ContentNode.objects.filter(parent=node):
            cid = str(child.id)
            if cid not in ids:
                ids.add(cid)
                queue.append(child)
    return ids


def _first_active_workflow_for_versioned_model_ids(
    model_class: type["models.Model"],
    object_ids: set[str],
) -> WorkflowInstance | None:
    """Return a blocking workflow instance if any id or its version chain is under review."""
    if not object_ids:
        return None

    queryset = model_class.objects.filter(id__in=object_ids)
    if not queryset.exists():
        return None

    all_version_ids: set[str] = set()
    for obj in queryset:
        all_version_ids.update(get_all_versions_in_chain(obj))

    if not all_version_ids:
        return None

    content_type = ContentType.objects.get_for_model(model_class)
    active_statuses = [
        WorkflowExecutionStatusChoices.SUBMITTED,
        WorkflowExecutionStatusChoices.ACTIVE,
        WorkflowExecutionStatusChoices.PAUSED,
    ]

    return (
        WorkflowInstance.objects.filter(
            content_type=content_type,
            object_id__in=all_version_ids,
            status__in=active_statuses,
        )
        .select_related("assigned_to", "submitted_by")
        .order_by("-submitted_at", "-created_at")
        .first()
    )


def check_active_workflow_on_related_content_under_node(
    content_node: "models.Model",
) -> WorkflowInstance | None:
    """Block delete if any Dataset, Dashboard, KPI, or KPIWithTrends under this node is in review.

    Scope is the ContentNode subtree rooted at ``content_node`` (including self):

    - **Datasets** linked to folder nodes in that subtree (``Dataset.node``).
    - **Dashboards** whose entity is any ContentNode in that subtree.
    - **KPI** placements (``KPIPlacement``) pointing at any ContentNode in that subtree.
    - **KPIWithTrends** referenced by placements whose ``topic`` ContentNode is in that subtree.

    Each check includes all versions in the object's version chain (same as ContentNode children).
    """
    from content.models import ContentNode
    from kpi.models import KPI, KPIPlacement, KPIWithTrends, KPIWithTrendsPlacement
    from superset_integration.models import Dashboard, Dataset

    if not isinstance(content_node, ContentNode):
        return None

    subtree_ids = get_content_node_subtree_ids(content_node)
    if not subtree_ids:
        return None

    cn_ct = ContentType.objects.get_for_model(ContentNode)

    folder_ids = set(
        ContentNode.objects.filter(
            id__in=subtree_ids,
            type="folder",
        ).values_list("id", flat=True),
    )

    dataset_ids = {
        str(pk)
        for pk in Dataset.objects.filter(node_id__in=folder_ids).values_list(
            "id",
            flat=True,
        )
    }
    blocking = _first_active_workflow_for_versioned_model_ids(Dataset, dataset_ids)
    if blocking:
        return blocking

    dashboard_ids = {
        str(pk)
        for pk in Dashboard.objects.filter(
            content_type=cn_ct,
            object_id__in=subtree_ids,
        ).values_list("id", flat=True)
    }
    blocking = _first_active_workflow_for_versioned_model_ids(Dashboard, dashboard_ids)
    if blocking:
        return blocking

    kpi_ids = {
        str(pk)
        for pk in KPIPlacement.objects.filter(
            content_type=cn_ct,
            object_id__in=subtree_ids,
        ).values_list("kpi_id", flat=True)
    }
    blocking = _first_active_workflow_for_versioned_model_ids(KPI, kpi_ids)
    if blocking:
        return blocking

    kwt_ids = {
        str(pk)
        for pk in KPIWithTrendsPlacement.objects.filter(
            topic_id__in=subtree_ids,
        ).values_list("kpi_with_trends_id", flat=True)
    }
    return _first_active_workflow_for_versioned_model_ids(KPIWithTrends, kwt_ids)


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
