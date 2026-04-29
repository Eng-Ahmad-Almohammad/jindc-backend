"""Search utility functions for category filtering and query normalization."""

import re
from typing import Set

from content.models import ContentNode

ARABIC_DIACRITICS_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
ARABIC_CHARS_RE = re.compile(r"[\u0600-\u06FF]")
PUNCTUATION_FOR_TSQUERY_RE = re.compile(r"[!&|:<']+")
ARABIC_PUNCTUATION_RE = re.compile(r"[،؛؟]+")
WHITESPACE_RE = re.compile(r"\s+")


def normalize_arabic(text: str) -> str:
    """Normalize Arabic text to improve recall across orthographic variants."""
    normalized = ARABIC_DIACRITICS_RE.sub("", text)
    normalized = normalized.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    normalized = normalized.replace("ى", "ي")
    normalized = normalized.replace("ة", "ه")
    normalized = ARABIC_PUNCTUATION_RE.sub(" ", normalized)
    normalized = PUNCTUATION_FOR_TSQUERY_RE.sub(" ", normalized)
    return WHITESPACE_RE.sub(" ", normalized).strip()


def sanitize_search_text(text: str) -> str:
    """Sanitize text for tsquery raw syntax usage."""
    sanitized = ARABIC_PUNCTUATION_RE.sub(" ", text)
    sanitized = PUNCTUATION_FOR_TSQUERY_RE.sub(" ", sanitized)
    return WHITESPACE_RE.sub(" ", sanitized).strip()


def contains_arabic(text: str) -> bool:
    """Return True when text contains Arabic characters."""
    return bool(ARABIC_CHARS_RE.search(text))


def is_short_arabic_query(text: str) -> bool:
    """Detect short single-token Arabic queries that need stricter fuzzy matching."""
    sanitized = sanitize_search_text(text)
    tokens = [token for token in sanitized.split() if token]
    return contains_arabic(sanitized) and len(tokens) == 1 and len(tokens[0]) <= 4


def build_raw_tsquery(text: str, *, min_prefix_len: int) -> str:
    """Build a raw tsquery string with configurable prefix threshold."""
    terms = text.split()
    if not terms:
        return ""
    return " & ".join(
        f"{term}:*" if len(term) >= min_prefix_len else term for term in terms
    )


def build_language_queries(query: str) -> tuple[str, str, str, str]:
    """Build normalized search strings and raw tsquery per language.

    Returns:
        tuple of (query_en, query_ar, raw_query_en, raw_query_ar)
    """
    query_en = sanitize_search_text(query)
    query_ar = normalize_arabic(query)
    raw_query_en = build_raw_tsquery(query_en, min_prefix_len=4)
    raw_query_ar = build_raw_tsquery(query_ar, min_prefix_len=2)
    return query_en, query_ar, raw_query_en, raw_query_ar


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
