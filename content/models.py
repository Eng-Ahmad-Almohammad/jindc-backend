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


class SectionMetadata(BaseModel):
    """Additional metadata specific to Section nodes."""

    node = models.OneToOneField(
        ContentNode,
        on_delete=models.CASCADE,
        related_name="section_meta",
        limit_choices_to={"type": "section"},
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

    def __str__(self: "SectionMetadata") -> str:
        """Return string representation."""
        return f"Metadata for {self.node.name_en}"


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
