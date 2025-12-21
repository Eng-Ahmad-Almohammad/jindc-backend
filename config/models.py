"""Models for config app."""

from django.db import models

from core.models import BaseModel


# Create your models here.
class PopulationGlobalVariables(BaseModel):
    """Global variables used in population formula."""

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
