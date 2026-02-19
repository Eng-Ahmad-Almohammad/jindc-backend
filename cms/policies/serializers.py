"""Serializers for CMS policies."""

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from cms.policies.models import PolicyPage


class PolicyPageListSerializer(serializers.ModelSerializer):
    """Public list serializer for PolicyPage (excludes descriptions to reduce payload)."""

    class Meta:
        """Meta options."""

        model = PolicyPage
        fields = [
            "id",
            "slug",
            "title_ar",
            "title_en",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class PolicyPageSerializer(serializers.ModelSerializer):
    """Public detail serializer for PolicyPage (includes descriptions)."""

    class Meta:
        """Meta options."""

        model = PolicyPage
        fields = [
            "id",
            "slug",
            "title_ar",
            "title_en",
            "description_ar",
            "description_en",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class PolicyPageAdminSerializer(serializers.ModelSerializer):
    """Admin serializer for PolicyPage (CRUD)."""

    class Meta:
        """Meta options."""

        model = PolicyPage
        fields = [
            "id",
            "slug",
            "title_ar",
            "title_en",
            "description_ar",
            "description_en",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self: "PolicyPageAdminSerializer", attrs: dict) -> dict:
        """Validate that maximum 6 policies exist."""
        # Only check on creation, not update
        if not self.instance and PolicyPage.objects.count() >= 6:
            raise serializers.ValidationError(
                {
                    "slug": [
                        _(
                            "Maximum 6 policies allowed. Please delete an existing policy before "
                            "creating a new one.",
                        ),
                    ],
                },
            )
        return attrs
