"""KPI models for managing Key Performance Indicators."""

from django.apps import apps
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords

from content.models import Governorate
from core.models import BaseModel, MultiLangMixin
from identity.models import User


class KPIRefreshPeriod(models.TextChoices):
    """Period for taking snapshots."""

    YEAR = "year", _("Year")
    QUARTER = "quarter", _("Quarter of Year")


class KPI(MultiLangMixin, BaseModel):
    """Key Performance Indicators fetched from Superset charts."""

    superset_chart_id = models.CharField(
        _("Superset Chart ID"),
        max_length=100,
        unique=False,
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

    icon_color = models.CharField(
        _("Icon Color"),
        max_length=7,
        default="#10b981",
        help_text=_("Hex color code for the icon (e.g., #10b981)"),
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

    current_year = models.IntegerField(
        _("Current Year"),
        help_text=_("Current year for the KPI (e.g., 2024)"),
        null=True,
        blank=True,
    )
    current_quarter = models.IntegerField(
        _("Current Quarter"),
        choices=[(1, "1"), (2, "2"), (3, "3"), (4, "4")],
        help_text=_("Current quarter (1, 2, 3, or 4)"),
        null=True,
        blank=True,
    )

    # Content versioning
    previous_version = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="next_versions",
        help_text=_("Previous published version of this KPI"),
    )
    version_number = models.IntegerField(
        default=1,
        help_text=_(
            "Version number (increments for each update of published content)",
        ),
    )
    is_archived = models.BooleanField(
        default=False,
        help_text=_("Whether this version is archived (replaced by newer version)"),
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="kpi_created_by",
    )

    history = HistoricalRecords()

    class Meta:
        """Meta options."""

        verbose_name = _("KPI")
        verbose_name_plural = _("KPIs")
        db_table = "kpi"
        indexes = [
            GinIndex(
                fields=["name_ar"],
                name="kpi_name_ar_trgm_gin",
                opclasses=["gin_trgm_ops"],
            ),
            GinIndex(
                fields=["name_en"],
                name="kpi_name_en_trgm_gin",
                opclasses=["gin_trgm_ops"],
            ),
        ]

    def __str__(self: "KPI") -> str:
        """Return string representation."""
        return f"{self.superset_chart_id} - {self.name_en}"

    @property
    def is_published(self: "KPI") -> bool:
        """Check if KPI is published via workflow."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(KPI),
                object_id=str(self.id),
            )
            return instance.is_published
        except workflow_instance_model.DoesNotExist:
            return False

    @property
    def workflow_status(self: "KPI") -> str | None:
        """Get workflow status if exists."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(KPI),
                object_id=str(self.id),
            )
            return instance.status
        except workflow_instance_model.DoesNotExist:
            return None

    def get_latest_published_version(self: "KPI") -> "KPI | None":
        """Get the latest published version (may be self or a newer version)."""
        newer_versions = self.next_versions.filter(is_archived=False).order_by(
            "-version_number",
        )

        for version in newer_versions:
            if version.is_published:
                return version.get_latest_published_version()

        if self.is_published:
            return self

        return None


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


class GovernorateKPI(MultiLangMixin, BaseModel):
    """Simple KPI scoped to a single governorate.

    This model is intentionally smaller than KPI/KPIWithTrends:
    - One governorate per KPI (no generic placements)
    - Single cached value (no trends / snapshots)
    - Uses workflow/versioning patterns similar to KPI for consistency
    """

    governorate = models.ForeignKey(
        Governorate,
        on_delete=models.CASCADE,
        related_name="governorate_kpis",
        help_text=_("Governorate this KPI belongs to"),
    )

    superset_chart_id = models.CharField(
        _("Superset Chart ID"),
        max_length=100,
        help_text=_("ID of the Superset chart with type 'big'"),
    )

    # Cached value from Superset big number chart
    cached_value = models.DecimalField(
        _("Cached Value"),
        max_digits=20,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Cached big number value for fast page loading"),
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

    # Content versioning (mirrors KPI/KPIWithTrends so workflow utils work)
    previous_version = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="next_versions",
        help_text=_("Previous published version of this Governorate KPI"),
    )
    version_number = models.IntegerField(
        default=1,
        help_text=_(
            "Version number (increments for each update of published content)",
        ),
    )
    is_archived = models.BooleanField(
        default=False,
        help_text=_("Whether this version is archived (replaced by newer version)"),
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="governorate_kpi_created_by",
    )

    history = HistoricalRecords()

    class Meta:
        """Meta options."""

        verbose_name = _("Governorate KPI")
        verbose_name_plural = _("Governorate KPIs")
        db_table = "governorate_kpi"
        indexes = [
            GinIndex(
                fields=["name_ar"],
                name="gov_kpi_name_ar_trgm",
                opclasses=["gin_trgm_ops"],
            ),
            GinIndex(
                fields=["name_en"],
                name="gov_kpi_name_en_trgm",
                opclasses=["gin_trgm_ops"],
            ),
        ]

    def __str__(self: "GovernorateKPI") -> str:
        """Return string representation."""
        return f"{self.superset_chart_id} - {self.name_en} ({self.governorate.code})"

    @property
    def is_published(self: "GovernorateKPI") -> bool:
        """Check if Governorate KPI is published via workflow."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(GovernorateKPI),
                object_id=str(self.id),
            )
            return instance.is_published
        except workflow_instance_model.DoesNotExist:
            return False

    @property
    def workflow_status(self: "GovernorateKPI") -> str | None:
        """Get workflow status if exists."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(GovernorateKPI),
                object_id=str(self.id),
            )
            return instance.status
        except workflow_instance_model.DoesNotExist:
            return None

    def get_latest_published_version(self: "GovernorateKPI") -> "GovernorateKPI | None":
        """Get the latest published version (may be self or a newer version)."""
        newer_versions = self.next_versions.filter(is_archived=False).order_by(
            "-version_number",
        )

        for version in newer_versions:
            if version.is_published:
                return version.get_latest_published_version()

        if self.is_published:
            return self

        return None


class KPIWithTrends(MultiLangMixin, BaseModel):
    """KPI Card with big number and trend chart.

    This is separate from KPI model because:
    - No refresh logic needed (data fetched on-demand from Superset)
    - No snapshot tracking (real-time data)
    - Different chart type (big_number_with_trend)
    - Different data structure (time series)
    - Different placement logic (MainPage/Gov + Topic)
    """

    superset_chart_id = models.CharField(
        _("Superset Chart ID"),
        max_length=100,
        help_text=_("ID of the Superset chart with type 'big_number'"),
    )

    # Source attribution (admin-provided)
    source_en = models.CharField(
        _("Source (English)"),
        max_length=255,
        blank=True,
        default="",
        help_text=_("Information source in English (e.g., 'Ministry of Economy')"),
    )

    source_ar = models.CharField(
        _("Source (Arabic)"),
        max_length=255,
        blank=True,
        default="",
        help_text=_("Information source in Arabic (e.g., 'وزارة الاقتصاد')"),
    )

    # Visual settings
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

    # Chart axis labels
    x_axis_label_en = models.CharField(
        _("X-Axis Label (English)"),
        max_length=100,
        blank=True,
        default="",
        help_text=_("Label for X-axis in English (e.g., 'Year', 'Month')"),
    )

    x_axis_label_ar = models.CharField(
        _("X-Axis Label (Arabic)"),
        max_length=100,
        blank=True,
        default="",
        help_text=_("Label for X-axis in Arabic (e.g., 'السنة', 'الشهر')"),
    )

    y_axis_label_en = models.CharField(
        _("Y-Axis Label (English)"),
        max_length=100,
        blank=True,
        default="",
        help_text=_("Label for Y-axis in English (e.g., 'Million JOD', 'Percentage')"),
    )

    y_axis_label_ar = models.CharField(
        _("Y-Axis Label (Arabic)"),
        max_length=100,
        blank=True,
        default="",
        help_text=_("Label for Y-axis in Arabic (e.g., 'مليون دينار', 'نسبة مئوية')"),
    )

    positive_change_color = models.CharField(
        _("Positive Change Color"),
        max_length=7,
        default="#10b981",
        help_text=_("Hex color code for positive percentage changes"),
    )

    negative_change_color = models.CharField(
        _("Negative Change Color"),
        max_length=7,
        default="#ef4444",
        help_text=_("Hex color code for negative percentage changes"),
    )

    # Cached data for fast page loading (collapsed cards)
    cached_value = models.DecimalField(
        _("Cached Value"),
        max_digits=20,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Cached big number value for fast page loading"),
    )

    cached_year = models.CharField(
        _("Cached Year"),
        max_length=4,
        blank=True,
        default="",
        help_text=_("Year extracted from cached data (e.g., '2025')"),
    )

    cached_trend_points = models.JSONField(
        _("Cached Trend Points"),
        default=list,
        blank=True,
        help_text=_(
            "Last 5-10 data points for drawing mock trend line. "
            "Format: [{'date': '2024-01-01', 'value': 1000}, ...]",
        ),
    )

    last_cached_at = models.DateTimeField(
        _("Last Cached At"),
        null=True,
        blank=True,
        help_text=_("Timestamp when cached value was last updated"),
    )

    cache_refresh_interval_hours = models.IntegerField(
        _("Cache Refresh Interval (Hours)"),
        default=24,
        help_text=_("How often to refresh cached value (in hours). Default: 24 hours"),
    )
    cached_trend_color = models.CharField(
        _("Cached Trend Color"),
        max_length=7,
        default="#10b981",
        help_text=_("Hex color code for cached trend color"),
    )
    max_cached_trend_points = models.IntegerField(
        _("Max Cached Trend Points"),
        default=10,
        help_text=_(
            "Maximum number of trend points to cache (for mock trend line). Default: 10",
        ),
    )

    # Content versioning
    previous_version = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="next_versions",
        help_text=_("Previous published version of this KPI With Trends"),
    )
    version_number = models.IntegerField(
        default=1,
        help_text=_(
            "Version number (increments for each update of published content)",
        ),
    )
    is_archived = models.BooleanField(
        default=False,
        help_text=_("Whether this version is archived (replaced by newer version)"),
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="kpi_with_trends_created_by",
    )

    history = HistoricalRecords()

    class Meta:
        """Meta options."""

        verbose_name = _("KPI With Trends")
        verbose_name_plural = _("KPIs With Trends")
        db_table = "kpi_with_trends"
        indexes = [
            GinIndex(
                fields=["name_ar"],
                name="kpi_trends_name_ar_trgm",
                opclasses=["gin_trgm_ops"],
            ),
            GinIndex(
                fields=["name_en"],
                name="kpi_trends_name_en_trgm",
                opclasses=["gin_trgm_ops"],
            ),
        ]

    def __str__(self: "KPIWithTrends") -> str:
        """Return string representation."""
        return f"{self.superset_chart_id} - {self.name_en}"

    @property
    def is_published(self: "KPIWithTrends") -> bool:
        """Check if KPI With Trends is published via workflow."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(KPIWithTrends),
                object_id=str(self.id),
            )
            return instance.is_published
        except workflow_instance_model.DoesNotExist:
            return False

    @property
    def workflow_status(self: "KPIWithTrends") -> str | None:
        """Get workflow status if exists."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(KPIWithTrends),
                object_id=str(self.id),
            )
            return instance.status
        except workflow_instance_model.DoesNotExist:
            return None

    def get_latest_published_version(self: "KPIWithTrends") -> "KPIWithTrends | None":
        """Get the latest published version (may be self or a newer version)."""
        newer_versions = self.next_versions.filter(is_archived=False).order_by(
            "-version_number",
        )

        for version in newer_versions:
            if version.is_published:
                return version.get_latest_published_version()

        if self.is_published:
            return self

        return None


class KPIWithTrendsPlacement(BaseModel):
    """Placement of a KPI With Trends.

    Placement logic:
    - KPIWithTrends are placed on MainPage or Governorate
    - But they are associated with a specific Topic or Section
    - Example: "Economy topic on MainPage" or "Agriculture section on Amman Governorate"

    The unique constraint ensures:
    - One KPIWithTrends per (MainPage/Gov + Topic/Section) combination
    - Same topic/section can have different KPIs on different places
    - Same place can have different topics/sections
    """

    kpi_with_trends = models.ForeignKey(
        KPIWithTrends,
        on_delete=models.CASCADE,
        related_name="placements",
    )

    # Place: MainPage or Governorate (using GenericForeignKey)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.CharField(max_length=26)
    place = GenericForeignKey("content_type", "object_id")

    # Topic or Section: The content node (topic or section) this KPI is associated with
    topic = models.ForeignKey(
        "content.ContentNode",
        on_delete=models.CASCADE,
        related_name="kpi_with_trends_placements",
        limit_choices_to={"type__in": ["topic", "section"]},
        help_text=_("The topic or section this KPI is associated with"),
    )

    class Meta:
        """Meta options."""

        unique_together = ("kpi_with_trends", "content_type", "object_id", "topic")
        verbose_name = _("KPI With Trends Placement")
        verbose_name_plural = _("KPI With Trends Placements")
        db_table = "kpi_with_trends_placement"

    def __str__(self: "KPIWithTrendsPlacement") -> str:
        """Return string representation."""
        place_name = str(self.place) if self.place else "Unknown"
        content_node_name = self.topic.name_en if self.topic else "Unknown"
        content_node_type = self.topic.type if self.topic else "unknown"
        return f"{self.kpi_with_trends.name_en} - {content_node_name} ({content_node_type}) on {place_name}"
