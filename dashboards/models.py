"""Models for the dashboards app."""

from django.contrib.auth import get_user_model
from django.db import models

from core.models import BaseModel

User = get_user_model()


class PublishedDashboard(BaseModel):
    """Published dashboard model for dashboards published into our app."""

    superset_id = models.IntegerField(
        unique=True,
        help_text="Superset dashboard ID",
    )
    embed_uuid = models.CharField(
        max_length=255,
        unique=True,
        help_text="Superset embed UUID for embedding",
    )
    title = models.CharField(
        max_length=255,
        help_text="Dashboard title",
    )
    url = models.URLField(
        help_text="Dashboard URL in Superset",
    )
    thumbnail_url = models.URLField(
        blank=True,
        null=True,
        help_text="Dashboard thumbnail URL",
    )

    class Meta:
        """Meta options for PublishedDashboard model."""

        ordering = ["-created_at"]
        verbose_name = "Published Dashboard"
        verbose_name_plural = "Published Dashboards"

    def __str__(self: "PublishedDashboard") -> str:
        """Return string representation of the published dashboard."""
        return f"{self.title}"


class SupersetConfiguration(BaseModel):
    """Configuration for Superset integration."""

    name = models.CharField(max_length=255, help_text="Configuration name")
    superset_url = models.URLField(help_text="Superset instance URL")
    superset_username = models.CharField(max_length=255, help_text="Superset username")
    superset_password = models.CharField(max_length=255, help_text="Superset password")
    is_active = models.BooleanField(
        default=True,
        help_text="Is this configuration active?",
    )

    class Meta:
        """Meta options for SupersetConfiguration model."""

        ordering = ["-created_at"]
        verbose_name = "Superset Configuration"
        verbose_name_plural = "Superset Configurations"

    def __str__(self: "SupersetConfiguration") -> str:
        """Return string representation of the configuration."""
        return self.name


class PublishedDataset(BaseModel):
    """Published dataset model for datasets published into our app."""

    superset_id = models.IntegerField(
        unique=True,
        help_text="Superset dataset ID",
    )
    table_name = models.CharField(
        max_length=255,
        help_text="Dataset table name",
    )
    database_name = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="Database name",
    )
    schema = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text="Dataset schema",
    )
    description = models.TextField(
        blank=True,
        null=True,
        help_text="Dataset description",
    )
    selected_columns = models.JSONField(
        default=list,
        blank=True,
        help_text="List of selected column names to publish",
    )
    selected_metrics = models.JSONField(
        default=list,
        blank=True,
        help_text="List of selected metrics to publish",
    )

    class Meta:
        """Meta options for PublishedDataset model."""

        ordering = ["-created_at"]
        verbose_name = "Published Dataset"
        verbose_name_plural = "Published Datasets"

    def __str__(self: "PublishedDataset") -> str:
        """Return string representation of the published dataset."""
        return f"{self.table_name}"


class SupersetGuestToken(BaseModel):
    """Guest tokens for Superset dashboard access."""

    dashboard = models.ForeignKey(
        PublishedDashboard,
        on_delete=models.CASCADE,
        related_name="guest_tokens",
        help_text="Dashboard this token is for",
    )
    user_id = models.CharField(
        max_length=255,
        help_text="User ID for the guest token",
    )
    token = models.TextField(help_text="Generated guest token")
    expires_at = models.DateTimeField(help_text="Token expiration time")
    is_used = models.BooleanField(default=False, help_text="Has this token been used?")

    class Meta:
        """Meta options for SupersetGuestToken model."""

        ordering = ["-created_at"]
        verbose_name = "Superset Guest Token"
        verbose_name_plural = "Superset Guest Tokens"

    def __str__(self: "SupersetGuestToken") -> str:
        """Return string representation of the guest token."""
        return f"Token for {self.dashboard.name} - {self.user_id}"
