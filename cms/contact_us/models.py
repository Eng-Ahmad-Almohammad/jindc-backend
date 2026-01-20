"""Contact Us models for CMS app."""

from django.core.exceptions import ValidationError
from django.core.validators import MinLengthValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel


class ContactUs(BaseModel):
    """Singleton model for contact us information.

    This model ensures only one instance exists in the database.
    """

    # Contact Information
    phone_number = models.CharField(
        _("Phone Number"),
        max_length=200,
        help_text=_("Contact phone number"),
    )
    email = models.EmailField(
        _("Email Address"),
        max_length=200,
        help_text=_("Contact email address"),
    )

    # Address Information
    address_ar = models.CharField(
        _("Address (Arabic)"),
        max_length=255,
        validators=[MinLengthValidator(2)],
        help_text=_("Physical address in Arabic"),
    )
    address_en = models.CharField(
        _("Address (English)"),
        max_length=255,
        validators=[MinLengthValidator(2)],
        help_text=_("Physical address in English"),
    )

    # Working Information
    working_days_en = models.CharField(
        _("Working Days (English)"),
        max_length=255,
        help_text=_("Working days in English (e.g., 'Sunday - Thursday')"),
    )
    working_days_ar = models.CharField(
        _("Working Days (Arabic)"),
        max_length=255,
        help_text=_("Working days in Arabic (e.g., 'الأحد - الخميس')"),
    )
    working_hours = models.CharField(
        _("Working Hours"),
        max_length=255,
        help_text=_("Working hours in 24-hour format (e.g., '09:00 - 17:00')"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Contact Us")
        verbose_name_plural = _("Contact Us")
        ordering = ["-created_at"]

    def __str__(self: "ContactUs") -> str:
        """Return string representation."""
        return "Contact Us Information"

    def clean(self: "ContactUs") -> None:
        """Validate that only one instance exists."""
        if not self.pk and ContactUs.objects.exists():
            # Check if another instance exists when creating a new one
            raise ValidationError(
                _(
                    "Only one Contact Us instance is allowed. Please update the existing instance instead.",
                ),
            )
        super().clean()

    def save(self: "ContactUs", *args: object, **kwargs: object) -> "ContactUs":
        """Override save to enforce singleton pattern."""
        self.full_clean()
        # If an instance already exists and this is a new instance, update the existing one
        if not self.pk:
            existing = ContactUs.objects.first()
            if existing:
                # Update the existing instance instead of creating a new one
                self.pk = existing.pk
                self.id = existing.id
                self.created_at = existing.created_at
        return super().save(*args, **kwargs)

    @classmethod
    def get_instance(cls: type["ContactUs"]) -> "ContactUs":
        """Get or create the singleton instance."""
        instance = cls.objects.first()
        if not instance:
            instance = cls.objects.create()
        return instance
