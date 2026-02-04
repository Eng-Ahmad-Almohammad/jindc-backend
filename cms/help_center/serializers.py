"""Serializers for CMS help center."""

from typing import Any

from rest_framework import serializers

from cms.help_center.models import HelpCenter
from utils.exceptions import FileSizeExceededError, InvalidFileTypeError
from utils.file import validate_file_by_size_and_mime_type


class HelpCenterSerializer(serializers.ModelSerializer):
    """Public serializer for HelpCenter."""

    class Meta:
        """Meta options."""

        model = HelpCenter
        fields = [
            "id",
            "name_ar",
            "name_en",
            "description_ar",
            "description_en",
            "media_file",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class HelpCenterAdminSerializer(serializers.ModelSerializer):
    """Admin serializer for HelpCenter (CRUD)."""

    media_file = serializers.FileField(required=False, allow_null=True)

    class Meta:
        """Meta options."""

        model = HelpCenter
        fields = [
            "id",
            "name_ar",
            "name_en",
            "description_ar",
            "description_en",
            "media_file",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_media_file(self: "HelpCenterAdminSerializer", value: Any) -> object:
        """Validate media file size and type."""
        if value:
            try:
                validate_file_by_size_and_mime_type(
                    file=value,
                    max_size_mb=10,
                    allowed_types=["PDF", "DOCX", "DOC"],
                )
            except FileSizeExceededError as e:
                raise serializers.ValidationError(str(e), code="max_file_size")
            except InvalidFileTypeError as e:
                raise serializers.ValidationError(str(e), code="invalid_mime_type")
        return value
