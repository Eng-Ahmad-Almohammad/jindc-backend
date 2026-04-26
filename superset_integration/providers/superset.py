"""Superset provider service."""

from __future__ import annotations

from typing import Any

from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import ValidationError

from .base import BaseProviderService


class SupersetProviderService(BaseProviderService):
    """Handles Superset embedding lifecycle.

    On create / update the service:
    1. Validates ``external_id`` is a valid integer Superset dashboard ID.
    2. Calls ``SupersetClientManager.enable_dashboard_embedding`` to register
       the dashboard for guest-token based embedding, storing the returned
       ``embed_uuid`` in ``embed_payload``.
    """

    def validate_config(
        self: "SupersetProviderService",
        config_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Ensure external_id is present and is a valid integer."""
        external_id = config_data.get("external_id")
        if not external_id:
            raise ValidationError(
                {
                    "external_id": [
                        _("Superset dashboard ID (external_id) is required."),
                    ],
                },
            )
        try:
            int(external_id)
        except (ValueError, TypeError):
            raise ValidationError(
                {
                    "external_id": [
                        _("Superset dashboard ID must be a valid integer."),
                    ],
                },
            )
        return config_data

    def prepare_embed_payload(
        self: "SupersetProviderService",
        config_data: dict[str, Any],
    ) -> dict[str, Any]:
        """Enable embedding in Superset and return the resulting embed_uuid payload."""
        from superset_integration.superset_client import SupersetClientManager

        superset_id = int(config_data["external_id"])
        try:
            SupersetClientManager.get_dashboard_by_id(superset_id)
        except Exception as exc:
            raise ValidationError(
                {
                    "external_id": [
                        _("Dashboard not found in Superset (ID: %(id)s).")
                        % {"id": superset_id},
                    ],
                },
            ) from exc

        embed_uuid = SupersetClientManager.enable_dashboard_embedding(superset_id)
        return {"embed_uuid": embed_uuid}
