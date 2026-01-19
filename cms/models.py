"""CMS models."""

from typing import Any

from django.contrib.auth import get_user_model
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel, MultiLangMixin


class FeedbackCategory(MultiLangMixin, BaseModel):
    """Category model for feedback classification."""

    class Meta:
        """Meta options."""

        verbose_name = _("Feedback Category")
        verbose_name_plural = _("Feedback Categories")
        ordering = ["name_en"]

    def __str__(self: "FeedbackCategory") -> str:
        """Return string representation."""
        return self.name_en


class FeedbackStatus(models.TextChoices):
    """Feedback status choices."""

    OPEN = "open", _("Open")
    CLOSED = "closed", _("Closed")


class Feedback(BaseModel):
    """Feedback model for public user submissions."""

    name = models.CharField(_("Name"), max_length=200)
    email = models.EmailField(_("Email"), max_length=200)
    category = models.ForeignKey(
        FeedbackCategory,
        on_delete=models.PROTECT,
        related_name="feedbacks",
        verbose_name=_("Category"),
    )
    subject = models.CharField(_("Subject"), max_length=200)
    feedback = models.TextField(_("Feedback"), max_length=5000)
    reference_number = models.CharField(
        _("Reference Number"),
        max_length=20,
        unique=True,
        editable=False,
        help_text=_("Customer-friendly ticket number (e.g., 2025-001)"),
    )
    status = models.CharField(
        _("Status"),
        max_length=10,
        choices=FeedbackStatus.choices,
        default=FeedbackStatus.OPEN,
    )
    employee = models.ForeignKey(
        get_user_model(),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replied_feedbacks",
        verbose_name=_("Employee"),
        help_text=_("Employee who replied to this feedback"),
    )
    reply = models.TextField(
        _("Reply"),
        max_length=5000,
        blank=True,
        null=True,
        help_text=_("Employee reply to the feedback"),
    )
    replied_at = models.DateTimeField(
        _("Replied At"),
        null=True,
        blank=True,
        help_text=_("Timestamp when the feedback was replied to"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Feedback")
        verbose_name_plural = _("Feedbacks")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["reference_number"]),
            models.Index(fields=["category"]),
        ]

    def __str__(self: "Feedback") -> str:
        """Return string representation."""
        return f"{self.reference_number} - {self.subject}"

    def save(self: "Feedback", *args: Any, **kwargs: Any) -> None:
        """Override save to generate reference_number if not set."""
        if not self.reference_number:
            self.reference_number = self._generate_reference_number()

        # Set replied_at when reply is added
        if self.reply and not self.replied_at:
            from django.utils import timezone

            self.replied_at = timezone.now()

        super().save(*args, **kwargs)

    @staticmethod
    def _generate_reference_number() -> str:
        """Generate a customer-friendly reference number in format YYYY-NNN."""
        current_year = timezone.now().year

        # Get all reference numbers for this year and find the max numeric part
        refs_this_year = Feedback.objects.filter(
            reference_number__startswith=f"{current_year}-",
        ).values_list("reference_number", flat=True)

        max_number = 0
        for ref in refs_this_year:
            try:
                # Extract the number part after the year (e.g., "2025-001" -> 1)
                number_part = int(ref.split("-")[1])
                max_number = max(max_number, number_part)
            except (ValueError, IndexError):
                # Skip invalid formats
                continue

        next_number = max_number + 1
        return f"{current_year}-{next_number:03d}"
