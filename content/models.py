"""Content app models for hierarchical content structure, metadata."""

from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel, MultiLangMixin
from identity.models import User
from workflow.models import WorkflowExecutionStatusChoices

# ============================================================
# =============== Hierarchy: Topic / Section / Folder ========
# ============================================================


class ContentNode(MultiLangMixin, BaseModel):
    """Core hierarchical content structure (Topic, Section, or Folder)."""

    TYPE_CHOICES = [
        ("topic", _("Topic")),
        ("section", _("Section")),
        ("folder", _("Folder")),
    ]

    type = models.CharField(_("Type"), max_length=20, choices=TYPE_CHOICES)
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="children",
        verbose_name=_("Parent Node"),
    )
    metadata = models.JSONField(_("Metadata"), default=dict, blank=True)
    # Content versioning
    previous_version = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="next_versions",
        help_text=_("Previous published version of this content node"),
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
        related_name="contentnode_created_by",
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Content Node")
        verbose_name_plural = _("Content Nodes")
        indexes = [
            GinIndex(
                fields=["name_ar"],
                name="content_node_name_ar_trgm",
                opclasses=["gin_trgm_ops"],
            ),
            GinIndex(
                fields=["name_en"],
                name="content_node_name_en_trgm",
                opclasses=["gin_trgm_ops"],
            ),
        ]

    def __str__(self: "ContentNode") -> str:
        """Return string representation."""
        return f"{self.get_type_display()} - {self.name_en}"

    @property
    def is_published(self: "ContentNode") -> bool:
        """Check if ContentNode is published via workflow."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(ContentNode),
                object_id=str(self.id),
            )
            return instance.status == WorkflowExecutionStatusChoices.COMPLETED
        except workflow_instance_model.DoesNotExist:
            return False

    @property
    def workflow_status(self: "ContentNode") -> str | None:
        """Get workflow status if exists."""
        workflow_instance_model = apps.get_model("workflow", "WorkflowInstance")
        try:
            instance = workflow_instance_model.objects.get(
                content_type=ContentType.objects.get_for_model(ContentNode),
                object_id=str(self.id),
            )
            return instance.status
        except workflow_instance_model.DoesNotExist:
            return None

    def get_latest_published_version(self: "ContentNode") -> "ContentNode | None":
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

    def get_root_topic(self: "ContentNode") -> "ContentNode | None":
        """Get the root topic for this content node.

        For topics: returns self
        For sections: returns parent (topic)
        For folders: traverses up to find the topic ancestor
        """
        if self.type == "topic":
            return self
        if self.type == "section" and self.parent and self.parent.type == "topic":
            return self.parent
        if self.type == "folder":
            # Traverse up to find topic
            current = self.parent
            while current:
                if current.type == "topic":
                    return current
                if (
                    current.type == "section"
                    and current.parent
                    and current.parent.type == "topic"
                ):
                    return current.parent
                current = current.parent
        return None


# ============================================================
# =============== Type-specific Metadata Models ==============
# ============================================================


class TopicMetadata(BaseModel):
    """Additional metadata specific to Topic nodes."""

    node = models.OneToOneField(
        ContentNode,
        on_delete=models.CASCADE,
        related_name="topic_meta",
        limit_choices_to={"type": "topic"},
    )
    icon = models.CharField(
        _("Icon"),
        max_length=100,
        blank=False,
        null=False,
        help_text=_("Lucide icon name (e.g., 'home', 'user', 'settings')"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Topic Metadata")
        verbose_name_plural = _("Topic Metadata")

    def __str__(self: "TopicMetadata") -> str:
        """Return string representation."""
        return f"Metadata for {self.node.name_en}"


class SectionRole(models.TextChoices):
    """Well-known roles for section metadata (still `ContentNode.type == "section"`)."""

    STANDARD = "standard", _("Standard section")
    MINISTRY_PLANNING_INDICATORS = "ministry_planning_indicators", _(
        "Ministry Planning Indicators",
    )


class SectionMetadata(BaseModel):
    """Additional metadata specific to Section nodes."""

    node = models.OneToOneField(
        ContentNode,
        on_delete=models.CASCADE,
        related_name="section_meta",
        limit_choices_to={"type": "section"},
    )
    section_role = models.CharField(
        _("Section role"),
        max_length=64,
        choices=SectionRole.choices,
        default=SectionRole.STANDARD,
        db_index=True,
        help_text=_(
            "Use Ministry Planning Indicators for the single system-wide MPI section.",
        ),
    )
    icon = models.CharField(
        _("Icon"),
        max_length=100,
        blank=False,
        null=False,
        help_text=_("Lucide icon name (e.g., 'home', 'user', 'settings')"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Section Metadata")
        verbose_name_plural = _("Section Metadata")
        constraints = [
            models.UniqueConstraint(
                fields=["section_role"],
                condition=models.Q(
                    section_role=SectionRole.MINISTRY_PLANNING_INDICATORS,
                ),
                name="content_sectionmeta_unique_mpi_section_role",
            ),
        ]

    def __str__(self: "SectionMetadata") -> str:
        """Return string representation."""
        return f"Metadata for {self.node.name_en}"


class TableMetadata(BaseModel):
    """Structured metadata for indicator/table documentation linked to folder nodes."""

    table_name_ar = models.CharField(
        _("Table name (Arabic)"),
        max_length=500,
    )
    table_name_en = models.CharField(
        _("Table name (English)"),
        max_length=500,
    )
    table_definition_ar = models.CharField(
        _("Table definition (Arabic)"),
        max_length=500,
        blank=True,
    )
    table_definition_en = models.CharField(
        _("Table definition (English)"),
        max_length=500,
        blank=True,
    )
    data_collecting_org_ar = models.CharField(
        _("Data collecting organization (Arabic)"),
        max_length=500,
        blank=True,
    )
    data_collecting_org_en = models.CharField(
        _("Data collecting organization (English)"),
        max_length=500,
        blank=True,
    )
    indicator_calculating_org_ar = models.CharField(
        _("Indicator calculating organization (Arabic)"),
        max_length=500,
        blank=True,
    )
    indicator_calculating_org_en = models.CharField(
        _("Indicator calculating organization (English)"),
        max_length=500,
        blank=True,
    )
    indicator_publishing_org_ar = models.CharField(
        _("Indicator publishing organization (Arabic)"),
        max_length=500,
        blank=True,
    )
    indicator_publishing_org_en = models.CharField(
        _("Indicator publishing organization (English)"),
        max_length=500,
        blank=True,
    )
    search_keywords_ar = models.CharField(
        _("Search keywords (Arabic)"),
        max_length=500,
        blank=True,
    )
    search_keywords_en = models.CharField(
        _("Search keywords (English)"),
        max_length=500,
        blank=True,
    )
    table_objectives_ar = models.CharField(
        _("Table objectives (Arabic)"),
        max_length=500,
        blank=True,
    )
    table_objectives_en = models.CharField(
        _("Table objectives (English)"),
        max_length=500,
        blank=True,
    )
    table_properties_ar = models.CharField(
        _("Table properties (Arabic)"),
        max_length=500,
    )
    table_properties_en = models.CharField(
        _("Table properties (English)"),
        max_length=500,
    )
    methodology_name_ar = models.CharField(
        _("Methodology name (Arabic)"),
        max_length=500,
        blank=True,
    )
    methodology_name_en = models.CharField(
        _("Methodology name (English)"),
        max_length=500,
        blank=True,
    )
    indicator_calculation_method_ar = models.CharField(
        _("Indicator calculation method (Arabic)"),
        max_length=500,
        blank=True,
    )
    indicator_calculation_method_en = models.CharField(
        _("Indicator calculation method (English)"),
        max_length=500,
        blank=True,
    )
    periodicity_ar = models.CharField(
        _("Periodicity (Arabic)"),
        max_length=500,
        blank=True,
    )
    periodicity_en = models.CharField(
        _("Periodicity (English)"),
        max_length=500,
        blank=True,
    )
    data_source_type_ar = models.CharField(
        _("Data source type (Arabic)"),
        max_length=500,
    )
    data_source_type_en = models.CharField(
        _("Data source type (English)"),
        max_length=500,
    )
    data_source_name_ar = models.CharField(
        _("Data source name (Arabic)"),
        max_length=500,
        blank=True,
    )
    data_source_name_en = models.CharField(
        _("Data source name (English)"),
        max_length=500,
        blank=True,
    )
    subject_name_ar = models.CharField(
        _("Subject name (Arabic)"),
        max_length=500,
    )
    subject_name_en = models.CharField(
        _("Subject name (English)"),
        max_length=500,
    )
    base_year_ar = models.CharField(
        _("Base year (Arabic)"),
        max_length=500,
        blank=True,
    )
    base_year_en = models.CharField(
        _("Base year (English)"),
        max_length=500,
        blank=True,
    )
    classifications_used_ar = models.CharField(
        _("Classifications used (Arabic)"),
        max_length=500,
        blank=True,
    )
    classifications_used_en = models.CharField(
        _("Classifications used (English)"),
        max_length=500,
        blank=True,
    )
    contact_person_ar = models.CharField(
        _("Contact person (Arabic)"),
        max_length=500,
        blank=True,
    )
    contact_person_en = models.CharField(
        _("Contact person (English)"),
        max_length=500,
        blank=True,
    )
    margin_of_error_ar = models.CharField(
        _("Margin of error (Arabic)"),
        max_length=500,
        blank=True,
    )
    margin_of_error_en = models.CharField(
        _("Margin of error (English)"),
        max_length=500,
        blank=True,
    )
    notes_ar = models.CharField(
        _("Notes (Arabic)"),
        max_length=500,
        blank=True,
    )
    notes_en = models.CharField(
        _("Notes (English)"),
        max_length=500,
        blank=True,
    )

    folder = models.OneToOneField(
        ContentNode,
        on_delete=models.CASCADE,
        related_name="table_metadata",
        limit_choices_to={"type": "folder"},
        verbose_name=_("Folder"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Table metadata")
        verbose_name_plural = _("Table metadata")

    def __str__(self: "TableMetadata") -> str:
        """Return string representation."""
        return self.table_name_en


class TableMetadataRelatedConcept(BaseModel):
    """Term/definition rows linked to table metadata (related concepts)."""

    table_metadata = models.ForeignKey(
        TableMetadata,
        on_delete=models.CASCADE,
        related_name="related_concepts",
    )
    term_ar = models.CharField(_("Term (Arabic)"), max_length=500, blank=True)
    definition_ar = models.CharField(
        _("Definition (Arabic)"),
        max_length=500,
        blank=True,
    )
    term_en = models.CharField(_("Term (English)"), max_length=500, blank=True)
    definition_en = models.CharField(
        _("Definition (English)"),
        max_length=500,
        blank=True,
    )
    sort_order = models.PositiveIntegerField(_("Sort order"), default=0)

    class Meta:
        """Meta options."""

        verbose_name = _("Table metadata related concept")
        verbose_name_plural = _("Table metadata related concepts")
        ordering = ["sort_order", "id"]

    def __str__(self: "TableMetadataRelatedConcept") -> str:
        """Return string representation."""
        return f"{self.term_en or self.term_ar or self.id}"


class TopicFollow(BaseModel):
    """Track which users follow which topics for change notifications."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="topic_follows",
        verbose_name=_("User"),
    )
    topic = models.ForeignKey(
        ContentNode,
        on_delete=models.CASCADE,
        related_name="followers",
        limit_choices_to={"type": "topic"},
        verbose_name=_("Topic"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Topic Follow")
        verbose_name_plural = _("Topic Follows")
        unique_together = ("user", "topic")
        indexes = [
            models.Index(fields=["user", "topic"]),
            models.Index(fields=["topic"]),
        ]

    def __str__(self: "TopicFollow") -> str:
        """Return string representation."""
        return f"{self.user.full_name} follows {self.topic.name_en}"


class Region(MultiLangMixin, BaseModel):
    """Region model."""

    class Meta:
        """Meta options."""

        verbose_name = _("Region")
        verbose_name_plural = _("Regions")
        indexes = [
            GinIndex(
                fields=["name_ar"],
                name="region_name_ar_trgm_gin",
                opclasses=["gin_trgm_ops"],
            ),
            GinIndex(
                fields=["name_en"],
                name="region_name_en_trgm_gin",
                opclasses=["gin_trgm_ops"],
            ),
        ]

    def __str__(self: "Region") -> str:
        """Return string representation."""
        return f"{self.name_en}"


class Governorate(MultiLangMixin, BaseModel):
    """Governorate model."""

    code = models.CharField(_("Code"), max_length=255)
    area = models.FloatField(_("Area"), default=0.0)
    nearest_governorate = models.ManyToManyField(
        "self",
        blank=True,
    )
    region = models.ForeignKey(
        "Region",
        on_delete=models.CASCADE,
        related_name="governorates",
        blank=False,
        null=False,
    )
    number_of_population_in_end_of_year = models.IntegerField(
        _("Number of Population in End of Year"),
        default=0,
    )
    growth_rate_of_population = models.FloatField(
        _("Growth Rate of Population"),
        default=0.0,
    )

    def __str__(self: "Governorate") -> str:
        """Return string representation."""
        return f"{self.name_en}"

    class Meta:
        """Meta options."""

        verbose_name = _("Governorate")
        verbose_name_plural = _("Governorates")
        indexes = [
            GinIndex(
                fields=["name_ar"],
                name="gov_name_ar_trgm_gin",
                opclasses=["gin_trgm_ops"],
            ),
            GinIndex(
                fields=["name_en"],
                name="gov_name_en_trgm_gin",
                opclasses=["gin_trgm_ops"],
            ),
        ]


class District(MultiLangMixin, BaseModel):
    """District model."""

    governorate = models.ForeignKey(
        "Governorate",
        on_delete=models.CASCADE,
        related_name="districts",
        blank=False,
        null=False,
    )

    class Meta:
        """Meta options."""

        indexes = [
            GinIndex(
                fields=["name_ar"],
                name="district_name_ar_trgm_gin",
                opclasses=["gin_trgm_ops"],
            ),
            GinIndex(
                fields=["name_en"],
                name="district_name_en_trgm_gin",
                opclasses=["gin_trgm_ops"],
            ),
        ]


class MainPage(BaseModel):
    """Main page model."""

    def __str__(self: "MainPage") -> str:
        """Return string representation."""
        return f"{self.id}"
