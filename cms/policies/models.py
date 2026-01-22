"""Policy page models for CMS app."""

from django.core.validators import MinLengthValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel


class PolicyPage(BaseModel):
    """Dynamic policy page content (admin can create/update/list)."""

    slug = models.SlugField(
        _("Slug"),
        max_length=100,
        unique=True,
        allow_unicode=True,
        validators=[MinLengthValidator(2)],
        help_text=_("Unique slug used in URLs (e.g., 'usage-policy')."),
    )

    title_ar = models.CharField(
        _("Title (Arabic)"),
        max_length=255,
        validators=[MinLengthValidator(2)],
        unique=True,
    )
    title_en = models.CharField(
        _("Title (English)"),
        max_length=255,
        validators=[MinLengthValidator(2)],
        unique=True,
    )

    description_ar = models.TextField(
        _("Description (Arabic)"),
        max_length=5000,
        validators=[MinLengthValidator(2)],
    )
    description_en = models.TextField(
        _("Description (English)"),
        max_length=5000,
        validators=[MinLengthValidator(2)],
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Policy Page")
        verbose_name_plural = _("Policy Pages")
        ordering = ["-created_at"]

    def __str__(self: "PolicyPage") -> str:
        """Return string representation."""
        return f"PolicyPage<{self.slug}>"
