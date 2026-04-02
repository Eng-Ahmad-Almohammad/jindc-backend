"""Models for the centralized audit trail."""

from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel
from identity.models import User


class AuditModuleChoices(models.TextChoices):
    """Fixed set of auditable modules."""

    RESEARCHER_APPLICATION = "researcher_application", _("Researcher application")
    REQUEST_DATA_APPLICATIONS = "request_data_applications", _(
        "Request Data applications",
    )
    EXTERNAL_ENTITY_EXCEL_APPLICATION = "external_entity_excel_application", _(
        "External entity Excel applications",
    )
    ORGANIZATION = "organization", _("Organization")
    CALENDAR_EVENTS = "calendar_events", _("Calendar events")
    CONTACT_US = "contact_us", _("Contact us")
    FAQ = "faq", _("FAQ")
    FEEDBACK = "feedback", _("Feedback")
    HELP_CENTER = "help_center", _("Help center")
    PLATFORMS = "platforms", _("Platforms")
    POLICIES = "policies", _("Policies")
    RIGHT_TO_ACCESS_INFORMATION = "right_to_access_information", _(
        "Right to access information",
    )
    SERVICE_INSTRUCTION = "service_instruction", _("Service instruction")
    SOCIAL_MEDIA = "social_media", _("Social media")
    POPULATION_CLOCK = "population_clock", _("Population clock")
    TOPIC = "topic", _("Topic")
    SECTION = "section", _("Section")
    FOLDER = "folder", _("Folder")
    TABLE_METADATA = "table_metadata", _("Table metadata")
    USERS = "users", _("Users")
    ROLES = "roles", _("Roles")
    KPI = "kpi", _("KPI")
    KPI_WITH_TRENDS = "kpi_with_trends", _("KPI with trends")
    GOVERNORATE_KPI = "governorate_kpi", _("Governorate KPI")
    DATASET = "dataset", _("Dataset")
    DATASET_CONFIGURATION = "dataset_configuration", _("Dataset Configuration")
    DASHBOARD = "dashboard", _("Dashboard")
    WORKFLOW_ACTIONS = "workflow_actions", _("Workflow actions")
    WORKFLOW_STEP_DEADLINE_CONFIG = "workflow_step_deadline_config", _(
        "Workflow step deadline configuration",
    )


# Keys that should never be exposed to API consumers if they appear inside
# JSONField payloads (e.g. `data_before` / `data_after` / `additional_data`).
# Keeping this centrally defined makes the response sanitization extensible.
AUDIT_LOG_JSONFIELD_EXCLUDED_KEYS = frozenset(
    {
        "created_by_id",
        "id",
        "is_archived",
        "last_cached_at",
        "max_cached_trend_points",
        "cache_refresh_interval_hours",
        "previous_version_id",
        "version_number",
    },
)

# Extra keys stripped only for `governorate_kpi` audit payloads (on top of
# `AUDIT_LOG_JSONFIELD_EXCLUDED_KEYS`).
AUDIT_LOG_GOVERNORATE_KPI_JSONFIELD_EXTRA_EXCLUDED_KEYS = frozenset(
    {
        "description_ar",
        "description_en",
    },
)


class AuditLog(BaseModel):
    """Append-only centralized audit trail entry."""

    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
        help_text=_("User who performed this action"),
    )
    action = models.CharField(
        _("Action"),
        max_length=255,
        help_text=_("Semantic action name, e.g. created, updated, submitted"),
    )
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    module = models.CharField(
        _("Module"),
        max_length=50,
        choices=AuditModuleChoices.choices,
    )
    source_ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True, default="")
    result = models.CharField(
        _("Result"),
        max_length=50,
        default="success",
        help_text=_("Outcome of the action, e.g. success, failure"),
    )
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )
    object_id = models.CharField(max_length=26, blank=True, default="")
    data_before = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Snapshot of field values before the action (old values)"),
    )
    data_after = models.JSONField(
        default=dict,
        blank=True,
        help_text=_("Snapshot of field values after the action (new values)"),
    )
    additional_data = models.JSONField(default=dict, blank=True)

    class Meta:
        """Meta options."""

        db_table = "audit_log"
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["actor", "timestamp"]),
            models.Index(fields=["module", "timestamp"]),
            models.Index(fields=["content_type", "object_id"]),
        ]

    def __str__(self: "AuditLog") -> str:
        """Return string representation."""
        actor_name = self.actor.full_name if self.actor else "System"
        return f"[{self.module}] {actor_name} – {self.action} ({self.result})"
