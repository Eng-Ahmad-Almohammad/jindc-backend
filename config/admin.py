"""Admin configuration for config app models."""

from django.contrib import admin
from django.utils.translation import gettext_lazy as _

from .models import PopulationGlobalVariables


@admin.register(PopulationGlobalVariables)
class PopulationGlobalVariablesAdmin(admin.ModelAdmin):
    """Admin interface for PopulationGlobalVariables."""

    list_display = [
        "id",
        "growth_rate_of_jordanian_population",
        "number_of_jordanian_population_in_end_of_year",
        "male_population_percentage",
        "female_population_percentage",
        "growth_rate_of_non_jordanian_population",
        "number_of_non_jordanian_population_in_end_of_year",
        "created_at",
        "updated_at",
    ]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            _("Basic Information"),
            {
                "fields": ["id"],
            },
        ),
        (
            _("Jordanian Population Variables"),
            {
                "fields": [
                    "growth_rate_of_jordanian_population",
                    "number_of_jordanian_population_in_end_of_year",
                ],
            },
        ),
        (
            _("Population Percentages"),
            {
                "fields": [
                    "male_population_percentage",
                    "female_population_percentage",
                ],
            },
        ),
        (
            _("Non-Jordanian Population Variables"),
            {
                "fields": [
                    "growth_rate_of_non_jordanian_population",
                    "number_of_non_jordanian_population_in_end_of_year",
                ],
            },
        ),
        (
            _("Timestamps"),
            {
                "fields": ["created_at", "updated_at"],
                "classes": ["collapse"],
            },
        ),
    ]

    def has_add_permission(
        self: "PopulationGlobalVariablesAdmin",
        request: object,
    ) -> bool:
        """Prevent adding more than one record."""
        if PopulationGlobalVariables.objects.exists():
            return False
        return super().has_add_permission(request)
