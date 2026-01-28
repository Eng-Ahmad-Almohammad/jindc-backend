"""Serializers for right to access information app models."""

from rest_framework import serializers

from cms.right_to_access_information.models import RightToAccessInformation


class RightToAccessInformationSerializer(serializers.ModelSerializer):
    """Serializer for RightToAccessInformation singleton model."""

    class Meta:
        """Meta options."""

        model = RightToAccessInformation
        fields = [
            "id",
            "url",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
