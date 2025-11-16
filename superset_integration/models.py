"""Superset integration models for configuration, datasets, and KPIs."""

from django.db import models
from django.utils.translation import gettext_lazy as _

from content.models import ContentNode, MultiLangMixin
from core.models import BaseModel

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


# ============================================================
# =============== KPIs (Superset-driven Display) =============
# ============================================================


class KPI(MultiLangMixin, BaseModel):
    """Key Performance Indicators fetched from Superset metrics."""

    identifier = models.CharField(
        _("KPI Superset Metric ID"),
        max_length=100,
        unique=True,
    )
    node = models.ForeignKey(
        ContentNode,
        on_delete=models.CASCADE,
        related_name="kpis",
        limit_choices_to={"type__in": ["topic", "section"]},
        null=True,
        blank=True,
        verbose_name=_("Content Node"),
    )
    arrow_color = models.CharField(
        _("Arrow Color"),
        max_length=10,
        choices=[("red", _("Red")), ("green", _("Green"))],
        blank=True,
        null=True,
    )

    class Meta:
        """Meta options."""

        verbose_name = _("KPI")
        verbose_name_plural = _("KPIs")

    def __str__(self: "KPI") -> str:
        """Return string representation."""
        return f"{self.identifier} - {self.name_en}"
