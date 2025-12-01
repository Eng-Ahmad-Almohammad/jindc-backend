"""Content app models for hierarchical content structure, metadata, and calendar events."""

from typing import Optional, Tuple

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel
from utils.upload import (
    section_metadata_upload_path,
    topic_banner_upload_path,
    topic_logo_upload_path,
    topic_quality_standards_upload_path,
)


def _initialize_storage_backends() -> Tuple[Optional[object], Optional[object]]:
    """Initialize storages based on MinIO configuration."""
    if getattr(settings, "USE_MINIO", True):
        from storage_utils.backends import ProxiedS3DownloadStorage, ProxiedS3MediaStorage

        return ProxiedS3MediaStorage(), ProxiedS3DownloadStorage()
    return None, None


media_storage, download_storage = _initialize_storage_backends()

# ============================================================
# =============== Base Mixins ================================
# ============================================================


class MultiLangMixin(models.Model):
    """Mixin for models that need multilingual name and description fields."""

    name_en = models.CharField(_("Name (English)"), max_length=255)
    name_ar = models.CharField(_("Name (Arabic)"), max_length=255)
    description_en = models.TextField(_("Description (English)"), blank=True, null=True)
    description_ar = models.TextField(_("Description (Arabic)"), blank=True, null=True)

    class Meta:
        """Meta options."""

        abstract = True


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

    class Meta:
        """Meta options."""

        verbose_name = _("Content Node")
        verbose_name_plural = _("Content Nodes")

    def __str__(self: "ContentNode") -> str:
        """Return string representation."""
        return f"{self.get_type_display()} - {self.name_en}"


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
    quality_standards_file = models.FileField(
        _("Quality Standards File"),
        upload_to=topic_quality_standards_upload_path,
        storage=download_storage,
        blank=True,
        null=True,
    )
    icon = models.CharField(
        _("Icon"),
        max_length=100,
        blank=False,
        null=False,
        help_text=_("Lucide icon name (e.g., 'home', 'user', 'settings')"),
    )
    logo = models.ImageField(
        _("Logo"),
        upload_to=topic_logo_upload_path,
        storage=media_storage,
        blank=False,
        null=False,
    )
    banner = models.ImageField(
        _("Banner"),
        upload_to=topic_banner_upload_path,
        storage=media_storage,
        blank=False,
        null=False,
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
    methodology_en = models.TextField(
        _("Methodology (English)"),
        blank=True,
        null=True,
        help_text=_("Methodology description in English"),
    )
    methodology_ar = models.TextField(
        _("Methodology (Arabic)"),
        blank=True,
        null=True,
        help_text=_("Methodology description in Arabic"),
    )
    metadata_file = models.FileField(
        _("Metadata File"),
        upload_to=section_metadata_upload_path,
        storage=download_storage,
        blank=True,
        null=True,
        help_text=_("Upload PDF, CSV, or Excel file"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Section Metadata")
        verbose_name_plural = _("Section Metadata")

    def __str__(self: "SectionMetadata") -> str:
        """Return string representation."""
        return f"Metadata for {self.node.name_en}"


# ============================================================
# =============== Calendar Events ============================
# ============================================================


class CalendarEvent(MultiLangMixin, BaseModel):
    """Calendar events that can be linked to content nodes or exist globally."""

    date = models.DateField(_("Date"))
    node = models.ForeignKey(
        ContentNode,
        on_delete=models.CASCADE,
        related_name="calendar_events",
        limit_choices_to={"type__in": ["topic", "section"]},
        null=True,
        blank=True,
        verbose_name=_("Content Node"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Calendar Event")
        verbose_name_plural = _("Calendar Events")
        ordering = ["-date"]

    def __str__(self: "CalendarEvent") -> str:
        """Return string representation."""
        return f"{self.name_en} - {self.date}"


class Region(MultiLangMixin, BaseModel):
    """Region model."""

    class Meta:
        """Meta options."""

        verbose_name = _("Region")
        verbose_name_plural = _("Regions")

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
    number_of_population_in_end_of_year = models.IntegerField(_("Number of Population in End of Year"), default=0)
    growth_rate_of_population = models.FloatField(_("Growth Rate of Population"), default=0.0)

    def __str__(self: "Governorate") -> str:
        """Return string representation."""
        return f"{self.name_en}"

    class Meta:
        """Meta options."""

        verbose_name = _("Governorate")
        verbose_name_plural = _("Governorates")


class District(MultiLangMixin, BaseModel):
    """District model."""

    governorate = models.ForeignKey(
        "Governorate",
        on_delete=models.CASCADE,
        related_name="districts",
        blank=False,
        null=False,
    )


class MainPage(BaseModel):
    """Main page model."""

    def __str__(self: "MainPage") -> str:
        """Return string representation."""
        return f"{self.id}"
