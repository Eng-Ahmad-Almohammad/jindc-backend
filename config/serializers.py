"""Serializers for config app models."""

from rest_framework import serializers

from .models import PopulationGlobalVariables


class PopulationGlobalVariablesSerializer(serializers.ModelSerializer):
    """Serializer for PopulationGlobalVariables."""

    class Meta:
        """Meta options."""

        model = PopulationGlobalVariables
        fields = [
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
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_male_population_percentage(
        self: "PopulationGlobalVariablesSerializer",
        value: float,
    ) -> float:
        """Validate male population percentage is between 0 and 1."""
        if value < 0 or value > 1:
            raise serializers.ValidationError(
                "Male population percentage must be between 0 and 1.",
                code="invalid_percentage",
            )

        return value

    def validate_female_population_percentage(
        self: "PopulationGlobalVariablesSerializer",
        value: float,
    ) -> float:
        """Validate female population percentage is between 0 and 1."""
        if value < 0 or value > 1:
            raise serializers.ValidationError(
                "Female population percentage must be between 0 and 1.",
                code="invalid_percentage",
            )

        return value

    def validate_growth_rate_of_jordanian_population(
        self: "PopulationGlobalVariablesSerializer",
        value: float,
    ) -> float:
        """Validate growth rate of jordanian population is between -1 and 1."""
        if value < -1 or value > 1:
            raise serializers.ValidationError(
                "Growth rate of jordanian population must be between -1 and 1.",
                code="invalid_percentage",
            )

        return value

    def validate_growth_rate_of_non_jordanian_population(
        self: "PopulationGlobalVariablesSerializer",
        value: float,
    ) -> float:
        """Validate growth rate of non-jordanian population is between -1 and 1."""
        if value < -1 or value > 1:
            raise serializers.ValidationError(
                "Growth rate of non-jordanian population must be between -1 and 1.",
                code="invalid_percentage",
            )

        return value

    def validate(self: "PopulationGlobalVariablesSerializer", attrs: dict) -> dict:
        """Validate singleton rule and percentage sum."""
        # Check if this is a create operation (no instance)
        if not self.instance and PopulationGlobalVariables.objects.exists():
            raise serializers.ValidationError(
                "Only one PopulationGlobalVariables record is allowed. "
                "Please update the existing record instead of creating a new one.",
                code="only_one_record_allowed",
            )

        # Validate that male + female percentages sum to 1
        male_percentage = attrs.get(
            "male_population_percentage",
            self.instance.male_population_percentage if self.instance else None,
        )
        female_percentage = attrs.get(
            "female_population_percentage",
            self.instance.female_population_percentage if self.instance else None,
        )

        if male_percentage is not None and female_percentage is not None:
            total = male_percentage + female_percentage
            if abs(total - 1.0) > 0.0001:  # Allow small floating point differences
                raise serializers.ValidationError(
                    {
                        "male_population_percentage": [
                            f"Male and female population percentages must sum to 1.0. "
                            f"Current sum: {total}",
                        ],
                        "female_population_percentage": [
                            f"Male and female population percentages must sum to 1.0. "
                            f"Current sum: {total}",
                        ],
                    },
                )

        return attrs
