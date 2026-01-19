"""Base search provider class."""

from abc import ABC, abstractmethod
from typing import Any


class BaseSearchProvider(ABC):
    """Base search provider class."""

    name: str = ""

    @abstractmethod
    def search(
        self: "BaseSearchProvider",
        query: str,
        limit: int = 10,
        **filters: Any,
    ) -> list[dict]:
        """Return a list of result dicts."""
        raise NotImplementedError

    def suggest(
        self: "BaseSearchProvider",
        query: str,
        limit: int = 5,
    ) -> list[dict]:
        """Return lightweight suggestions for autocomplete.

        Default implementation uses search and extracts minimal fields.
        Providers can override for optimized queries.

        Returns:
            List of dicts with: id, type, title_en, title_ar
        """
        results = self.search(query, limit=limit)
        return [
            {
                "id": r.get("id"),
                "type": r.get("type"),
                "title_en": r.get("title_en") or r.get("name_en"),
                "title_ar": r.get("title_ar") or r.get("name_ar"),
            }
            for r in results
        ]
