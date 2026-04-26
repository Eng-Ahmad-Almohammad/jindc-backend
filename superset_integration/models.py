"""Superset integration models for configuration, datasets, and dashboards."""

from django.apps import apps
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.contrib.postgres.indexes import GinIndex
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from content.models import ContentNode
from core.models import BaseModel, MultiLangMixin
from identity.models import User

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
    """Represents a dataset/table from Superset linked to a folder or shared users."""

    node = models.ForeignKey(
        ContentNode,
        on_delete=models.CASCADE,
        related_name="datasets",
        limit_choices_to={"type": "folder"},
        verbose_name=_("Content Node"),
        null=True,
        blank=True,
    )
    superset_dataset_id = models.CharField(
        _("Superset Dataset ID"),
        max_length=100,
        unique=False,
    )
    name_en = models.CharField(_("Dataset Name (English)"), max_length=255)
    name_ar = models.CharField(_("Dataset Name (Arabic)"), max_length=255)
    previous_version = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="next_versions",
        help_text=_("Previous version of this dataset (for versioning)."),
    )
    version_number = models.IntegerField(
        default=1,
        help_text=_(
            "Version number of this dataset. Increments when creating new versions.",
        ),
    )
    is_archived = models.BooleanField(
        default=False,
        help_text=_("Whether this version is archived (replaced by newer version)."),
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dataset_created_by",
    )
    shared_with_users = models.ManyToManyField(
        User,
        blank=True,
        related_name="shared_datasets",
        verbose_name=_("Shared with users"),
        help_text=_(
            "Users who can access this dataset when it's not linked to a node.",
        ),
    )
    selected_columns = models.JSONField(
        default=list,
        blank=True,
        help_text=(
            "List of column mappings with 'name' (Superset column) and 'label' (admin alias). "
            "Format: [{'name': 'column_name', 'label': 'Display Name'}, ...]"
        ),
    )

    class Meta:
        """Meta options."""

        ordering = ["-created_at"]
        verbose_name = _("Dataset")
        verbose_name_plural = _("Datasets")
        indexes = [
            GinIndex(fields=["selected_columns"], name="selected_cols_gin"),
            GinIndex(
                fields=["name_ar"],
                name="dataset_name_ar_trgm_gin",
                opclasses=["gin_trgm_ops"],
            ),
            GinIndex(
                fields=["name_en"],
                name="dataset_name_en_trgm_gin",
                opclasses=["gin_trgm_ops"],
            ),
        ]

    def __str__(self: "Dataset") -> str:
        """Return string representation."""
        return f"{self.name_en} ({self.superset_dataset_id})"

    def clean(self: "Dataset") -> None:
        """Validate placement mode: either node-linked or user-shared, not both."""
        super().clean()
        # For unsaved instances M2M relation cannot be read, this is fully enforced in serializer.
        shared_count = self.shared_with_users.count() if self.pk else 0
        has_node = self.node_id is not None
        has_shared_users = shared_count > 0

        if has_node == has_shared_users:
            raise ValidationError(
                _("Dataset must be linked to exactly one mode: node or shared users."),
            )

    @property
    def is_published(self: "Dataset") -> bool:
        """Check if Dataset is published via workflow."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(Dataset),
                object_id=str(self.id),
            )
            return instance.is_published
        except workflow_instance_model.DoesNotExist:
            return False

    @property
    def workflow_status(self: "Dataset") -> str | None:
        """Get workflow status if exists."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(Dataset),
                object_id=str(self.id),
            )
            return instance.status
        except workflow_instance_model.DoesNotExist:
            return None

    def get_column_mapping(self: "Dataset") -> dict:
        """Return a mapping of column names to labels from selected_columns.

        Returns:
            Dict mapping 'name' -> 'label' for each column in selected_columns.
            Returns empty dict if selected_columns is empty or invalid.
        """
        if not self.selected_columns:
            return {}

        mapping = {}
        for col in self.selected_columns:
            if isinstance(col, dict):
                name = col.get("name")
                label = col.get("label") or col.get("name", "")
                if name:
                    mapping[name] = label
        return mapping

    def get_latest_published_version(self: "Dataset") -> "Dataset | None":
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

    def get_column_names(self: "Dataset") -> list[str]:
        """Extract column names from selected_columns for Superset queries.

        Returns:
            List of Superset column names.
        """
        if not self.selected_columns or not isinstance(self.selected_columns, list):
            return []

        return [
            col["name"]
            for col in self.selected_columns
            if isinstance(col, dict) and "name" in col
        ]

    def get_column_label(self: "Dataset", column_name: str) -> str:
        """Get the admin-defined label for a column name.

        Args:
            column_name: The Superset column name.

        Returns:
            The admin-defined label, or the column name if no label exists.
        """
        mapping = self.get_column_mapping()
        return mapping.get(column_name, column_name)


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
        help_text=(
            "List of column names (strings) from the dataset's selected_columns. "
            "These are the Superset column names (the 'name' field from selected_columns objects)."
        ),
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
# =============== Provider Config Choices ====================
# ============================================================


class ProviderChoices(models.TextChoices):
    """Supported BI dashboard providers."""

    SUPERSET = "superset", _("Superset")
    FLOURISH = "flourish", _("Flourish")
    METABASE = "metabase", _("Metabase")
    POWER_BI = "power_bi", _("Power BI")


class EmbedTypeChoices(models.TextChoices):
    """Mechanism used to embed the dashboard."""

    SCRIPT = "script", _("Script Embed")
    IFRAME = "iframe", _("iFrame Embed")
    TOKEN = "token", _("Token-based Embed")


# ============================================================
# =============== Dashboards (Superset-driven Display) ======
# ============================================================


class Dashboard(MultiLangMixin, BaseModel):
    """Dashboards fetched from Superset."""

    superset_dashboard_id_en = models.CharField(
        _("Superset Dashboard ID (English)"),
        max_length=100,
        unique=False,
    )
    superset_dashboard_id_ar = models.CharField(
        _("Superset Dashboard ID (Arabic)"),
        max_length=100,
        unique=False,
        help_text=_("Optional Arabic dashboard ID for multilingual support"),
    )
    embed_uuid_en = models.CharField(
        _("Embed UUID (English)"),
        max_length=255,
        unique=False,
        blank=True,
        null=True,
        help_text=_("Superset embed UUID for embedding (English)"),
    )
    embed_uuid_ar = models.CharField(
        _("Embed UUID (Arabic)"),
        max_length=255,
        unique=False,
        blank=True,
        null=True,
        help_text=_("Superset embed UUID for embedding (Arabic)"),
    )
    previous_version = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="next_versions",
        help_text=_("Previous version of this dashboard (for versioning)."),
    )
    version_number = models.IntegerField(
        default=1,
        help_text=_(
            "Version number of this dashboard. Increments when creating new versions.",
        ),
    )
    is_archived = models.BooleanField(
        default=False,
        help_text=_("Whether this version is archived (replaced by newer version)."),
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dashboard_created_by",
    )
    shared_with_users = models.ManyToManyField(
        User,
        blank=True,
        related_name="shared_dashboards",
        verbose_name=_("Shared with users"),
        help_text=_("Users who can access this dashboard when sharing is restricted."),
    )
    # Direct entity relationship (replaces DashboardPlacement)
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        help_text=_("Type of entity this dashboard belongs to"),
    )
    object_id = models.CharField(
        max_length=26,
        help_text=_("ID of the entity this dashboard belongs to"),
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
            GinIndex(
                fields=["name_ar"],
                name="dashboard_name_ar_trgm_gin",
                opclasses=["gin_trgm_ops"],
            ),
            GinIndex(
                fields=["name_en"],
                name="dashboard_name_en_trgm_gin",
                opclasses=["gin_trgm_ops"],
            ),
        ]

    def __str__(self: "Dashboard") -> str:
        """Return string representation."""
        return f"{self.superset_dashboard_id_en} - {self.name_en}"

    @property
    def is_published(self: "Dashboard") -> bool:
        """Check if Dashboard is published via workflow."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(Dashboard),
                object_id=str(self.id),
            )
            return instance.is_published
        except workflow_instance_model.DoesNotExist:
            return False

    @property
    def workflow_status(self: "Dashboard") -> str | None:
        """Get workflow status if exists."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(Dashboard),
                object_id=str(self.id),
            )
            return instance.status
        except workflow_instance_model.DoesNotExist:
            return None

    def get_latest_published_version(self: "Dashboard") -> "Dashboard | None":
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


# ============================================================
# =============== Dashboard Provider Config ==================
# ============================================================


class DashboardProviderConfig(BaseModel):
    """Provider-specific embedding configuration for a Dashboard.

    Each row represents a single provider+language combination, decoupling
    the Dashboard model from any specific BI vendor.  For example, a dashboard
    can have one Flourish script config for English and one for Arabic, or a
    Superset token-based config per language.
    """

    dashboard = models.ForeignKey(
        Dashboard,
        on_delete=models.CASCADE,
        related_name="provider_configs",
        verbose_name=_("Dashboard"),
    )
    provider = models.CharField(
        _("Provider"),
        max_length=20,
        choices=ProviderChoices.choices,
    )
    language = models.CharField(
        _("Language"),
        max_length=10,
        default="multi",
        help_text=_(
            "Language code: 'en', 'ar', or 'multi' for language-neutral embeds.",
        ),
    )
    embed_type = models.CharField(
        _("Embed Type"),
        max_length=20,
        choices=EmbedTypeChoices.choices,
    )
    external_id = models.CharField(
        _("External ID"),
        max_length=255,
        blank=True,
        null=True,
        help_text=_(
            "Provider-specific identifier (e.g. Superset integer dashboard ID).",
        ),
    )
    embed_payload = models.JSONField(
        _("Embed Payload"),
        default=dict,
        blank=True,
        help_text=_(
            "Provider-specific embed data.  "
            "Superset: {'embed_uuid': '...'}. "
            "Flourish: {'html': '<div ...>...</div><script ...>'}. "
            "Metabase/PowerBI: {'embed_url': '...', 'token': '...'}.",
        ),
    )
    is_active = models.BooleanField(
        _("Active"),
        default=True,
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Dashboard Provider Config")
        verbose_name_plural = _("Dashboard Provider Configs")
        constraints = [
            models.UniqueConstraint(
                fields=("dashboard", "provider", "language"),
                condition=models.Q(is_active=True),
                name="unique_active_dashboard_provider_language",
            ),
        ]
        indexes = [
            models.Index(
                fields=["provider", "is_active"],
                name="dpc_provider_active_idx",
            ),
            models.Index(
                fields=["dashboard", "is_active"],
                name="dpc_dashboard_active_idx",
            ),
        ]

    def __str__(self: "DashboardProviderConfig") -> str:
        """Return string representation."""
        return f"{self.dashboard_id} [{self.provider}/{self.language}]"
