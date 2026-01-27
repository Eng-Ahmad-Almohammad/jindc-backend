"""FAQ models for CMS app."""

from django.core.validators import MaxLengthValidator, MinLengthValidator
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel


class FAQ(BaseModel):
    """FAQ model with question and answer in Arabic and English."""

    question_ar = models.CharField(
        _("Question (Arabic)"),
        max_length=500,
        validators=[MinLengthValidator(2), MaxLengthValidator(500)],
        help_text=_("Question text in Arabic"),
    )
    question_en = models.CharField(
        _("Question (English)"),
        max_length=500,
        validators=[MinLengthValidator(2), MaxLengthValidator(500)],
        help_text=_("Question text in English"),
    )
    answer_ar = models.TextField(
        _("Answer (Arabic)"),
        validators=[MinLengthValidator(2), MaxLengthValidator(5000)],
        help_text=_("Answer text in Arabic"),
    )
    answer_en = models.TextField(
        _("Answer (English)"),
        validators=[MinLengthValidator(2), MaxLengthValidator(5000)],
        help_text=_("Answer text in English"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("FAQ")
        verbose_name_plural = _("FAQs")
        ordering = ["-created_at"]

    def __str__(self: "FAQ") -> str:
        """Return string representation."""
        return f"FAQ<{self.question_en[:50]}>"
