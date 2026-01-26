"""Service instructions models for CMS app."""

from typing import Any

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel


class ServiceChoices(models.TextChoices):
    """Service choices for service instructions."""

    TRANSFER_TO_RESEARCHER = "transfer_to_researcher", _(
        "Transfer to Researcher Service",
    )
    STATISTICAL_DATA_REQUEST = "statistical_data_request", _(
        "Statistical Data Request Service",
    )


class ServiceInstruction(BaseModel):
    """Service instruction model with text in Arabic and English."""

    service = models.CharField(
        _("Service"),
        max_length=50,
        choices=ServiceChoices.choices,
        unique=True,
        help_text=_("The service this instruction is for"),
    )
    text_ar = models.TextField(
        _("Text (Arabic)"),
        help_text=_("Instruction text in Arabic"),
    )
    text_en = models.TextField(
        _("Text (English)"),
        help_text=_("Instruction text in English"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Service Instruction")
        verbose_name_plural = _("Service Instructions")
        ordering = ["-created_at"]

    def clean(self: "ServiceInstruction") -> None:
        """Validate that maximum 2 service instructions exist and one per service."""
        # Check if another instruction with the same service exists
        if not self.pk:
            existing = ServiceInstruction.objects.filter(service=self.service).first()
            if existing:
                raise ValidationError(
                    _(
                        f"An instruction for '{self.get_service_display()}' already exists. "
                        "Please update the existing instruction instead.",
                    ),
                )
            # Check total count
            if ServiceInstruction.objects.count() >= 2:
                raise ValidationError(
                    _(
                        "Maximum 2 service instructions allowed (one per service). "
                        "Please delete an existing instruction before creating a new one.",
                    ),
                )

    def save(self: "ServiceInstruction", *args: Any, **kwargs: Any) -> None:
        """Override save to call clean validation."""
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self: "ServiceInstruction") -> str:
        """Return string representation."""
        return f"ServiceInstruction<{self.get_service_display()}>"
