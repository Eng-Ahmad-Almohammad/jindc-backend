"""Serializers for CMS platforms."""

from rest_framework import serializers

from cms.platforms.models import Platform


class PlatformSerializer(serializers.ModelSerializer):
    """Public serializer for Platform."""

    class Meta:
        """Meta options."""

        model = Platform
        fields = [
            "id",
            "name_ar",
            "name_en",
            "url",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class PlatformAdminSerializer(serializers.ModelSerializer):
    """Admin serializer for Platform (CRUD)."""

    class Meta:
        """Meta options."""

        model = Platform
        fields = [
            "id",
            "name_ar",
            "name_en",
            "url",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
