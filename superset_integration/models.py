"""Superset integration models for configuration, datasets, and KPIs."""

from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils.translation import gettext_lazy as _

from content.models import ContentNode
from core.models import BaseModel, MultiLangMixin

# ============================================================
# =============== Superset Configuration =====================
# ============================================================


class SupersetConfig(BaseModel):
    """Configuration for connecting to Apache Superset instance."""

    name = models.CharField(_("Configuration Name"), max_length=100, unique=True)
    base_url = models.URLField(_("Superset Base URL"))
    username = models.CharField(_("Username"), max_length=100)
    password = models.CharField(_("Password / API Key"), max_length=255)
    is_active = models.BooleanField(default=True)

    class Meta:
        """Meta options."""

        verbose_name = _("Superset Configuration")
        verbose_name_plural = _("Superset Configurations")

    def __str__(self: "SupersetConfig") -> str:
        """Return string representation."""
        return self.name


# ============================================================
# =============== Datasets (Superset Tables) =================
# ============================================================


class Dataset(BaseModel):
    """Represents a dataset/table from Superset linked to a folder node."""

    node = models.ForeignKey(
        ContentNode,
        on_delete=models.CASCADE,
        related_name="datasets",
        limit_choices_to={"type": "folder"},
        verbose_name=_("Content Node"),
    )
    superset_dataset_id = models.CharField(
        _("Superset Dataset ID"),
        max_length=100,
        unique=True,
    )
    name_en = models.CharField(_("Dataset Name (English)"), max_length=255)
    name_ar = models.CharField(_("Dataset Name (Arabic)"), max_length=255)
    is_published = models.BooleanField(_("Is Published"), default=False)
    selected_columns = models.JSONField(
        default=list,
        blank=True,
        help_text="List of selected column names to publish",
    )

    class Meta:
        """Meta options."""

        ordering = ["-created_at"]
        verbose_name = _("Dataset")
        verbose_name_plural = _("Datasets")

    def __str__(self: "Dataset") -> str:
        """Return string representation."""
        return f"{self.name_en} ({self.superset_dataset_id})"


class DatasetConfiguration(BaseModel):
    """Configuration for a dataset with custom column selection."""

    dataset = models.ForeignKey(
        Dataset,
        on_delete=models.CASCADE,
        related_name="configurations",
        verbose_name=_("Dataset"),
    )
    columns = models.JSONField(
        default=list,
        blank=True,
        help_text="List of column names for this configuration",
    )

    class Meta:
        """Meta options."""

        ordering = ["-created_at"]
        verbose_name = _("Dataset Configuration")
        verbose_name_plural = _("Dataset Configurations")

    def __str__(self: "DatasetConfiguration") -> str:
        """Return string representation."""
        return f"Config for {self.dataset.name_en}"


# ============================================================
# =============== KPIs (Superset-driven Display) =============
# ============================================================


class KPI(MultiLangMixin, BaseModel):
    """Key Performance Indicators fetched from Superset metrics."""

    superset_dataset_id = models.CharField(
        _("Superset Dataset ID"),
        max_length=100,
        unique=True,
    )
    column = models.CharField(
        _("Column Name"),
        max_length=100,
    )

    has_arrow = models.BooleanField(
        _("Has Arrow"),
        default=False,
    )

    last_value = models.CharField(blank=True, null=True, max_length=255)

    icon = models.CharField(
        _("Icon"),
        max_length=100,
        blank=False,
        null=False,
        help_text=_("Lucide icon name (e.g., 'home', 'user', 'settings')"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("KPI")
        verbose_name_plural = _("KPIs")

    def __str__(self: "KPI") -> str:
        """Return string representation."""
        return f"{self.superset_dataset_id} - {self.name_en}"


class KPIPlacement(BaseModel):
    """Placement of a KPI on a content node."""

    kpi = models.ForeignKey(KPI, on_delete=models.CASCADE, related_name="placements")

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.CharField(max_length=26)
    entity = GenericForeignKey("content_type", "object_id")

    class Meta:
        """Meta options."""

        unique_together = ("kpi", "content_type", "object_id")
        verbose_name = _("KPI Placement")
        verbose_name_plural = _("KPI Placements")


# ============================================================
# =============== Dashboards (Superset-driven Display) ======
# ============================================================


class Dashboard(MultiLangMixin, BaseModel):
    """Dashboards fetched from Superset."""

    superset_dashboard_id = models.CharField(
        _("Superset Dashboard ID"),
        max_length=100,
        unique=True,
    )
    embed_uuid = models.CharField(
        _("Embed UUID"),
        max_length=255,
        unique=True,
        blank=True,
        null=True,
        help_text="Superset embed UUID for embedding",
    )
    is_published = models.BooleanField(_("Is Published"), default=False)
    # Direct entity relationship (replaces DashboardPlacement)
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        help_text="Type of entity this dashboard belongs to",
    )
    object_id = models.CharField(
        max_length=26,
        help_text="ID of the entity this dashboard belongs to",
    )
    entity = GenericForeignKey("content_type", "object_id")

    class Meta:
        """Meta options."""

        verbose_name = _("Dashboard")
        verbose_name_plural = _("Dashboards")
        # For non-folder entities: one dashboard per entity (enforced in serializer)
        # For folder: multiple dashboards allowed per folder
        indexes = [
            models.Index(fields=["content_type", "object_id"]),
        ]

    def __str__(self: "Dashboard") -> str:
        """Return string representation."""
        return f"{self.superset_dashboard_id} - {self.name_en}"
