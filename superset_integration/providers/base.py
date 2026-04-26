"""Abstract base class for dashboard provider services."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseProviderService(ABC):
    """Contract that every BI provider service must implement.

    A provider service is responsible for two things:
    - ``validate_config``: structural / domain validation of the raw config dict
      submitted by the API caller.  Raise ``rest_framework.exceptions.ValidationError``
      on bad input.
    - ``prepare_embed_payload``: return the ``embed_payload`` dict that will be
      persisted in ``DashboardProviderConfig.embed_payload``.  This is where any
      external API calls (e.g. calling Superset to enable embedding) happen.
    """

    @abstractmethod
    def validate_config(
        self: "BaseProviderService",
        config_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Validate provider-specific config dict.

        Must return the validated (and possibly normalised) config dict.
        Raise ``rest_framework.exceptions.ValidationError`` for invalid input.
        """

    @abstractmethod
    def prepare_embed_payload(
        self: "BaseProviderService",
        config_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Compute and return the ``embed_payload`` to persist.

        May perform external API calls.  Should raise ``ValidationError`` for
        user-fixable problems (e.g. dashboard not found in Superset) or a plain
        ``Exception`` for infrastructure failures (which the view turns into 500).
        """
