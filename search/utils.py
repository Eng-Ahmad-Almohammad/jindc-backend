"""Search utility functions for category filtering."""

from typing import Set

from content.models import ContentNode


def get_descendant_node_ids(node_ids: list[str]) -> Set[str]:
    """Get all descendant node IDs (excluding the nodes themselves) for given topic/section IDs.

    This function recursively collects all child nodes (sections, folders) under
    the given topics/sections. When filtering by category, we want to search WITHIN
    the category, not the category itself.

    Args:
        node_ids: List of ContentNode IDs (topics or sections)

    Returns:
        Set of all descendant node IDs (children and below, excluding input nodes)
    """
    if not node_ids:
        return set()

    # Don't include the input nodes - we want to search WITHIN categories, not the categories themselves
    all_node_ids: Set[str] = set()

    # Get all direct children recursively
    def collect_children(parent_ids: list[str]) -> None:
        """Recursively collect all children of given parent IDs."""
        if not parent_ids:
            return

        children = ContentNode.objects.filter(parent_id__in=parent_ids).values_list(
            "id",
            flat=True,
        )
        child_ids = list(children)

        if child_ids:
            all_node_ids.update(child_ids)
            # Recursively collect children of children
            collect_children(child_ids)

    collect_children(node_ids)

    return all_node_ids


def get_all_folder_ids_under_nodes(node_ids: list[str]) -> Set[str]:
    """Get all folder node IDs under the given topics/sections.

    Args:
        node_ids: List of ContentNode IDs (topics or sections)

    Returns:
        Set of folder node IDs
    """
    descendant_ids = get_descendant_node_ids(node_ids)
    if not descendant_ids:
        return set()

    # Get all folders from descendants
    folder_ids = ContentNode.objects.filter(
        id__in=descendant_ids,
        type="folder",
    ).values_list("id", flat=True)

    return set(folder_ids)
