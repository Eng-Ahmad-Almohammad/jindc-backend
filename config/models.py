"""Models for config app."""

from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel


# Create your models here.
class PopulationGlobalVariables(BaseModel):
    """Singleton model for global variables used in population formula."""

    # Four national variables
    growth_rate_of_jordanian_population = models.FloatField()
    number_of_jordanian_population_in_end_of_year = models.IntegerField()
    male_population_percentage = models.FloatField()
    female_population_percentage = models.FloatField()
    growth_rate_of_non_jordanian_population = models.FloatField()
    number_of_non_jordanian_population_in_end_of_year = models.IntegerField()

    def __str__(self: "PopulationGlobalVariables") -> str:
        """Return string representation."""
        return "Population Global Variables"

    def clean(self: "PopulationGlobalVariables") -> None:
        """Validate that only one instance exists."""
        if not self.pk and PopulationGlobalVariables.objects.exists():
            raise ValidationError(
                _(
                    "Only one PopulationGlobalVariables instance is allowed. "
                    "Please update the existing instance instead.",
                ),
            )
        super().clean()

    def save(
        self: "PopulationGlobalVariables",
        *args: object,
        **kwargs: object,
    ) -> "PopulationGlobalVariables":
        """Override save to enforce singleton pattern (upsert)."""
        self.full_clean()
        if not self.pk:
            existing = PopulationGlobalVariables.objects.first()
            if existing:
                self.pk = existing.pk
                self.id = existing.id
                self.created_at = existing.created_at
        return super().save(*args, **kwargs)
