"""KPI models for managing Key Performance Indicators."""

from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords

from core.models import BaseModel, MultiLangMixin


class KPIRefreshPeriod(models.TextChoices):
    """Period for taking snapshots."""

    YEAR = "year", _("Year")
    QUARTER = "quarter", _("Quarter of Year")


class KPI(MultiLangMixin, BaseModel):
    """Key Performance Indicators fetched from Superset charts."""

    superset_chart_id = models.CharField(
        _("Superset Chart ID"),
        max_length=100,
        unique=True,
        help_text=_("ID of the Superset chart with type 'big'"),
    )

    refresh_period = models.CharField(
        _("Refresh Period"),
        max_length=20,
        choices=KPIRefreshPeriod.choices,
        default=KPIRefreshPeriod.YEAR,
        help_text=_("Period for taking snapshots: year or quarter"),
    )

    positive_change_color = models.CharField(
        _("Positive Change Color"),
        max_length=7,
        default="#10b981",
        help_text=_("Hex color code for positive percentage changes (e.g., #10b981)"),
    )

    negative_change_color = models.CharField(
        _("Negative Change Color"),
        max_length=7,
        default="#ef4444",
        help_text=_("Hex color code for negative percentage changes (e.g., #ef4444)"),
    )

    # Snapshot tracking fields
    current_value = models.DecimalField(
        _("Current Value"),
        max_digits=20,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Current snapshot value"),
    )

    previous_value = models.DecimalField(
        _("Previous Value"),
        max_digits=20,
        decimal_places=2,
        null=True,
        blank=True,
        default=None,
        help_text=_("Previous snapshot value for comparison"),
    )

    last_snapshot_date = models.DateTimeField(
        _("Last Snapshot Date"),
        null=True,
        blank=True,
        help_text=_("Date when the last snapshot was taken"),
    )

    icon = models.CharField(
        _("Icon"),
        max_length=100,
        blank=False,
        null=False,
        help_text=_("Lucide icon name (e.g., 'home', 'user', 'settings')"),
    )

    unit_en = models.CharField(
        _("Unit (English)"),
        max_length=50,
        blank=True,
        default="",
        help_text=_("Unit of measurement in English (e.g., 'people', 'USD', 'kg')"),
    )

    unit_ar = models.CharField(
        _("Unit (Arabic)"),
        max_length=50,
        blank=True,
        default="",
        help_text=_("Unit of measurement in Arabic (e.g., 'أشخاص', 'دولار', 'كجم')"),
    )

    history = HistoricalRecords()

    class Meta:
        """Meta options."""

        verbose_name = _("KPI")
        verbose_name_plural = _("KPIs")
        db_table = "kpi"

    def __str__(self: "KPI") -> str:
        """Return string representation."""
        return f"{self.superset_chart_id} - {self.name_en}"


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


class KPIRefreshJobStatus(models.TextChoices):
    """Status of a KPI refresh job."""

    RUNNING = "running", _("Running")
    COMPLETED = "completed", _("Completed")
    FAILED = "failed", _("Failed")


class KPIRefreshJob(BaseModel):
    """Log of a KPI refresh job execution."""

    status = models.CharField(
        _("Status"),
        max_length=20,
        choices=KPIRefreshJobStatus.choices,
        default=KPIRefreshJobStatus.RUNNING,
    )
    started_at = models.DateTimeField(_("Started At"), auto_now_add=True)
    completed_at = models.DateTimeField(_("Completed At"), null=True, blank=True)
    total_kpis = models.IntegerField(_("Total KPIs"), default=0)
    processed_kpis = models.IntegerField(_("Processed KPIs"), default=0)
    successful_kpis = models.IntegerField(_("Successful KPIs"), default=0)
    failed_kpis = models.IntegerField(_("Failed KPIs"), default=0)
    skipped_kpis = models.IntegerField(_("Skipped KPIs"), default=0)
    error_message = models.TextField(_("Error Message"), blank=True, null=True)
    execution_time_seconds = models.FloatField(
        _("Execution Time (seconds)"),
        null=True,
        blank=True,
    )

    class Meta:
        """Meta options."""

        verbose_name = _("KPI Refresh Job")
        verbose_name_plural = _("KPI Refresh Jobs")
        db_table = "kpi_refresh_job"
        ordering = ["-started_at"]

    def __str__(self: "KPIRefreshJob") -> str:
        """Return string representation."""
        return f"Job {self.id} - {self.status} - {self.started_at}"


class KPIRefreshJobLogStatus(models.TextChoices):
    """Status of a KPI refresh job log."""

    SUCCESS = "success", _("Success")
    FAILED = "failed", _("Failed")
    SKIPPED = "skipped", _("Skipped")


class KPIRefreshJobLog(BaseModel):
    """Log of individual KPI processing within a refresh job."""

    job = models.ForeignKey(
        KPIRefreshJob,
        on_delete=models.CASCADE,
        related_name="kpi_logs",
    )
    kpi = models.ForeignKey(KPI, on_delete=models.CASCADE, related_name="refresh_logs")
    status = models.CharField(
        _("Status"),
        max_length=20,
        choices=KPIRefreshJobLogStatus.choices,
    )
    previous_value = models.DecimalField(
        _("Previous Value"),
        max_digits=20,
        decimal_places=2,
        null=True,
        blank=True,
    )
    new_value = models.DecimalField(
        _("New Value"),
        max_digits=20,
        decimal_places=2,
        null=True,
        blank=True,
    )
    error_message = models.TextField(_("Error Message"), blank=True, null=True)
    processing_time_seconds = models.FloatField(
        _("Processing Time (seconds)"),
        null=True,
        blank=True,
    )

    class Meta:
        """Meta options."""

        verbose_name = _("KPI Refresh Job Log")
        verbose_name_plural = _("KPI Refresh Job Logs")
        db_table = "kpi_refresh_job_log"
        ordering = ["-created_at"]

    def __str__(self: "KPIRefreshJobLog") -> str:
        """Return string representation."""
        return f"{self.kpi.name_en} - {self.status} - {self.created_at}"
