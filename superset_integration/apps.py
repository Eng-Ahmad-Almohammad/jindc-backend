"""Superset integration app config."""

from django.apps import AppConfig


class SupersetIntegrationConfig(AppConfig):
    """Superset integration app config."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "superset_integration"
