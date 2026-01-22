"""Platform models for CMS app."""

from django.core.validators import MaxLengthValidator, MinLengthValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel


class Platform(BaseModel):
    """Platform model with name in Arabic and English, plus URL."""

    name_ar = models.CharField(
        _("Name (Arabic)"),
        max_length=500,
        validators=[MinLengthValidator(2), MaxLengthValidator(500)],
        help_text=_("Platform name in Arabic"),
    )
    name_en = models.CharField(
        _("Name (English)"),
        max_length=500,
        validators=[MinLengthValidator(2), MaxLengthValidator(500)],
        help_text=_("Platform name in English"),
    )
    url = models.URLField(
        _("URL"),
        help_text=_("Platform URL"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Platform")
        verbose_name_plural = _("Platforms")
        ordering = ["-created_at"]

    def __str__(self: "Platform") -> str:
        """Return string representation."""
        return f"Platform<{self.name_en}>"
