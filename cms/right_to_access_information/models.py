"""Right to access information models for CMS app."""

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel


class RightToAccessInformation(BaseModel):
    """Singleton model for right to access information.

    This model ensures only one instance exists in the database.
    """

    url = models.URLField(
        _("URL"),
        help_text=_("URL for the right to access information"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Right to Access Information")
        verbose_name_plural = _("Right to Access Information")
        ordering = ["-created_at"]

    def __str__(self: "RightToAccessInformation") -> str:
        """Return string representation."""
        return "Right to Access Information"

    def clean(self: "RightToAccessInformation") -> None:
        """Validate that only one instance exists."""
        if not self.pk and RightToAccessInformation.objects.exists():
            # Check if another instance exists when creating a new one
            raise ValidationError(
                _(
                    "Only one Right to Access Information instance is allowed. "
                    "Please update the existing instance instead.",
                ),
            )
        super().clean()

    def save(
        self: "RightToAccessInformation",
        *args: object,
        **kwargs: object,
    ) -> "RightToAccessInformation":
        """Override save to enforce singleton pattern."""
        self.full_clean()
        # If an instance already exists and this is a new instance, update the existing one
        if not self.pk:
            existing = RightToAccessInformation.objects.first()
            if existing:
                # Update the existing instance instead of creating a new one
                self.pk = existing.pk
                self.id = existing.id
                self.created_at = existing.created_at
        return super().save(*args, **kwargs)

    @classmethod
    def get_instance(
        cls: type["RightToAccessInformation"],
    ) -> "RightToAccessInformation":
        """Get or create the singleton instance."""
        instance = cls.objects.first()
        if not instance:
            instance = cls.objects.create()
        return instance
