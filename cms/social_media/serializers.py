"""Serializers for CMS social media."""

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from cms.social_media.models import SocialMedia


class SocialMediaSerializer(serializers.ModelSerializer):
    """Public serializer for SocialMedia."""

    class Meta:
        """Meta options."""

        model = SocialMedia
        fields = [
            "id",
            "icon",
            "url",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class SocialMediaAdminSerializer(serializers.ModelSerializer):
    """Admin serializer for SocialMedia (CRUD)."""

    class Meta:
        """Meta options."""

        model = SocialMedia
        fields = [
            "id",
            "icon",
            "url",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self: "SocialMediaAdminSerializer", attrs: dict) -> dict:
        """Validate that maximum 5 social media entries exist."""
        # Only check on creation, not update
        if not self.instance and SocialMedia.objects.count() >= 5:
            raise serializers.ValidationError(
                {
                    "url": [
                        _(
                            "Maximum 5 social media entries allowed. Please delete an existing entry before creating "
                            "a new one.",
                        ),
                    ],
                },
            )
        return attrs
