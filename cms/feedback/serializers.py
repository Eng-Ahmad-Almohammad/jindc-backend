"""Serializers for CMS app models."""

from rest_framework import serializers

from cms.feedback.models import Feedback, FeedbackCategory
from identity.serializers import UserSerializer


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


class FeedbackAdminListSerializer(serializers.ModelSerializer):
    """Admin serializer for Feedback list view.

    Includes all feedback fields for comprehensive admin listing.
    """

    category = FeedbackCategorySerializer(read_only=True)
    employee = UserSerializer(read_only=True)
    has_reply = serializers.SerializerMethodField()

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
            "employee",
            "reply",
            "has_reply",
            "created_at",
            "updated_at",
            "replied_at",
        ]
        read_only_fields = ["__all__"]

    def get_has_reply(self: "FeedbackAdminListSerializer", obj: Feedback) -> bool:
        """Check if feedback has a reply."""
        return bool(obj.reply and obj.reply.strip())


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


class FeedbackReplySerializer(serializers.Serializer):
    """Serializer for replying to feedback (admin only).

    When a reply is added, the feedback status is automatically set to "closed".
    Users cannot manually change the status through this endpoint.
    """

    reply = serializers.CharField(required=True, max_length=5000)


class FeedbackAdminDetailSerializer(serializers.ModelSerializer):
    """Admin serializer for Feedback detail view (includes reply information)."""

    category = FeedbackCategorySerializer(read_only=True)
    employee = UserSerializer(read_only=True)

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
            "employee",
            "reply",
            "created_at",
            "updated_at",
            "replied_at",
        ]
        read_only_fields = ["__all__"]
