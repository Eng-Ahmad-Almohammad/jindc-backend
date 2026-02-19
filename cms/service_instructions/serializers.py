"""Serializers for CMS service instructions."""

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from cms.service_instructions.models import ServiceInstruction


class ServiceInstructionSerializer(serializers.ModelSerializer):
    """Public serializer for ServiceInstruction."""

    class Meta:
        """Meta options."""

        model = ServiceInstruction
        fields = [
            "id",
            "service",
            "text_ar",
            "text_en",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class ServiceInstructionAdminSerializer(serializers.ModelSerializer):
    """Admin serializer for ServiceInstruction (CRUD)."""

    class Meta:
        """Meta options."""

        model = ServiceInstruction
        fields = [
            "id",
            "service",
            "text_ar",
            "text_en",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self: "ServiceInstructionAdminSerializer", attrs: dict) -> dict:
        """Validate that maximum 2 service instructions exist and one per service."""
        # Only check on creation, not update
        if not self.instance:
            service = attrs.get("service")
            # Check if another instruction with the same service exists
            if service and ServiceInstruction.objects.filter(service=service).exists():
                raise serializers.ValidationError(
                    {
                        "service": [
                            _(
                                "An instruction for this service already exists. "
                                "Please update the existing instruction instead.",
                            ),
                        ],
                    },
                    code="unique",
                )
            # Check total count
            if ServiceInstruction.objects.count() >= 2:
                raise serializers.ValidationError(
                    {
                        "service": [
                            _(
                                "Maximum 2 service instructions allowed (one per service). "
                                "Please delete an existing instruction before creating a new one.",
                            ),
                        ],
                    },
                    code="max_service_instructions_allowed",
                )
        return attrs
