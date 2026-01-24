"""Social media models for CMS app."""

from typing import Any

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel


class SocialMedia(BaseModel):
    """Social media model with icon and URL."""

    icon = models.CharField(
        _("Icon"),
        max_length=100,
        help_text=_("Lucide icon name (e.g., 'facebook', 'twitter', 'instagram')"),
        unique=True,
    )
    url = models.URLField(
        _("URL"),
        help_text=_("Social media URL"),
        unique=True,
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Social Media")
        verbose_name_plural = _("Social Media")
        ordering = ["-created_at"]

    def clean(self: "SocialMedia") -> None:
        """Validate that maximum 5 social media entries exist."""
        if not self.pk and SocialMedia.objects.count() >= 5:
            raise ValidationError(
                _(
                    "Maximum 5 social media entries allowed. Please delete an existing entry before "
                    "creating a new one.",
                ),
            )

    def save(self: "SocialMedia", *args: Any, **kwargs: Any) -> None:
        """Override save to call clean validation."""
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self: "SocialMedia") -> str:
        """Return string representation."""
        return f"SocialMedia<{self.icon}>"
