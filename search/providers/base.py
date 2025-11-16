"""Base search provider class."""

from abc import ABC, abstractmethod


class BaseSearchProvider(ABC):
    """Base search provider class."""

    name: str = ""

    @abstractmethod
    def search(self: "BaseSearchProvider", query: str, limit: int = 10) -> list[dict]:
        """Return a list of result dicts."""
        raise NotImplementedError
