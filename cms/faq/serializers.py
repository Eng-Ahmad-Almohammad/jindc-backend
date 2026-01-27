"""Serializers for CMS FAQ."""

from rest_framework import serializers

from cms.faq.models import FAQ


class FAQSerializer(serializers.ModelSerializer):
    """Public serializer for FAQ."""

    class Meta:
        """Meta options."""

        model = FAQ
        fields = [
            "id",
            "question_ar",
            "question_en",
            "answer_ar",
            "answer_en",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class FAQAdminSerializer(serializers.ModelSerializer):
    """Admin serializer for FAQ (CRUD)."""

    class Meta:
        """Meta options."""

        model = FAQ
        fields = [
            "id",
            "question_ar",
            "question_en",
            "answer_ar",
            "answer_en",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
