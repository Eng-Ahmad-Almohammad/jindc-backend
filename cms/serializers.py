"""Serializers for CMS app models."""

from rest_framework import serializers

from cms.models import Feedback, FeedbackCategory


class FeedbackCategorySerializer(serializers.ModelSerializer):
    """Serializer for FeedbackCategory (public read-only)."""

    class Meta:
        """Meta options."""

        model = FeedbackCategory
        fields = [
            "id",
            "name_en",
            "name_ar",
            "description_en",
            "description_ar",
        ]
        read_only_fields = ["__all__"]


class FeedbackPublicCreateSerializer(serializers.ModelSerializer):
    """Serializer for public feedback submission (create only, anonymous)."""

    category = serializers.PrimaryKeyRelatedField(
        queryset=FeedbackCategory.objects.all(),
        help_text="ID of the feedback category",
    )

    class Meta:
        """Meta options."""

        model = Feedback
        fields = [
            "name",
            "email",
            "category",
            "subject",
            "feedback",
        ]


class FeedbackPublicResponseSerializer(serializers.ModelSerializer):
    """Serializer for feedback response after creation (public-safe fields only)."""

    category = FeedbackCategorySerializer(read_only=True)

    class Meta:
        """Meta options."""

        model = Feedback
        fields = [
            "id",
            "reference_number",
            "name",
            "email",
            "category",
            "subject",
            "feedback",
            "status",
            "created_at",
        ]
        read_only_fields = ["__all__"]
