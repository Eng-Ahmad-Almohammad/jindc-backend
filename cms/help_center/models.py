"""Help center models for CMS app."""

from django.core.validators import MaxLengthValidator, MinLengthValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel
from storage_utils.backends import ProxiedS3DownloadStorage
from utils.upload import help_center_media_upload_path


class HelpCenter(BaseModel):
    """Help center model with name, description, and media file."""

    name_ar = models.CharField(
        _("Name (Arabic)"),
        max_length=500,
        validators=[MinLengthValidator(2), MaxLengthValidator(500)],
        help_text=_("Name in Arabic"),
    )
    name_en = models.CharField(
        _("Name (English)"),
        max_length=500,
        validators=[MinLengthValidator(2), MaxLengthValidator(500)],
        help_text=_("Name in English"),
    )
    description_ar = models.TextField(
        _("Description (Arabic)"),
        validators=[MinLengthValidator(2), MaxLengthValidator(1000)],
        help_text=_("Description in Arabic"),
    )
    description_en = models.TextField(
        _("Description (English)"),
        validators=[MinLengthValidator(2), MaxLengthValidator(1000)],
        help_text=_("Description in English"),
    )
    media_file = models.FileField(
        _("Media File"),
        storage=ProxiedS3DownloadStorage(),
        upload_to=help_center_media_upload_path,
        help_text=_("Media file (PDF only - max 10MB)"),
        blank=True,
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Help Center")
        verbose_name_plural = _("Help Centers")
        ordering = ["-created_at"]

    def __str__(self: "HelpCenter") -> str:
        """Return string representation."""
        return f"HelpCenter<{self.name_en[:50]}>"
