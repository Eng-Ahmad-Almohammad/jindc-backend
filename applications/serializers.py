"""Serializers for the applications app."""

from typing import Any

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from applications.models import ResearcherApplication
from cms.service_instructions.models import ServiceChoices, ServiceInstruction
from utils.exceptions import FileSizeExceededError, InvalidFileTypeError
from utils.file import validate_file_by_size_and_mime_type


class ResearcherApplicationCreateSerializer(serializers.ModelSerializer):
    """Create serializer for researcher capability applications."""

    terms_accepted = serializers.BooleanField(
        required=True,
        help_text=_("Whether the user has accepted the service terms."),
    )

    class Meta:
        """Meta options."""

        model = ResearcherApplication
        fields = [
            "reason",
            "terms_accepted",
            "proof_document",
            "service_instruction",
        ]

    def validate_terms_accepted(
        self: "ResearcherApplicationCreateSerializer",
        value: bool,
    ) -> bool:
        """Ensure terms are accepted."""
        if not value:
            raise serializers.ValidationError(
                _("You must accept the service terms to submit an application."),
            )
        return value

    def validate_proof_document(
        self: "ResearcherApplicationCreateSerializer",
        value: Any,
    ) -> Any:
        """Validate proof document file type and size."""
        if value:
            try:
                validate_file_by_size_and_mime_type(
                    file=value,
                    max_size_mb=5,
                    allowed_types=["PDF"],
                )
            except FileSizeExceededError as e:
                raise serializers.ValidationError(str(e), code="max_file_size")
            except InvalidFileTypeError as e:
                raise serializers.ValidationError(str(e), code="invalid_mime_type")
        return value

    def validate_service_instruction(
        self: "ResearcherApplicationCreateSerializer",
        value: ServiceInstruction,
    ) -> ServiceInstruction:
        """Validate that the service instruction is for the researcher service."""
        if not value:
            raise serializers.ValidationError(
                _("Service instruction is required."),
            )
        if value.service != ServiceChoices.TRANSFER_TO_RESEARCHER:
            raise serializers.ValidationError(
                _(
                    "Service instruction must be for the Transfer to Researcher service.",
                ),
            )
        return value

    def validate(self: "ResearcherApplicationCreateSerializer", attrs: dict) -> dict:
        """Validate the application data."""
        request = self.context.get("request")
        if request and request.user:
            # Check if user already has the RESEARCHER capability
            from identity.models import PublicCapabilitiesChoices, PublicCapability

            has_researcher_capability = PublicCapability.objects.filter(
                user=request.user,
                capability_code=PublicCapabilitiesChoices.RESEARCHER,
                verified=True,
            ).exists()

            if has_researcher_capability:
                raise serializers.ValidationError(
                    {
                        "detail": _(
                            "You already have the researcher capability. "
                            "You cannot submit a new application.",
                        ),
                    },
                )

            # Check if user already has an active application
            from django.contrib.contenttypes.models import ContentType

            from workflow.models import WorkflowExecutionStatusChoices, WorkflowInstance

            active_statuses = [
                WorkflowExecutionStatusChoices.DRAFT,
                WorkflowExecutionStatusChoices.SUBMITTED,
                WorkflowExecutionStatusChoices.ACTIVE,
                WorkflowExecutionStatusChoices.PAUSED,
            ]
            content_type = ContentType.objects.get_for_model(ResearcherApplication)
            existing = WorkflowInstance.objects.filter(
                content_type=content_type,
                object_id__in=ResearcherApplication.objects.filter(
                    user=request.user,
                ).values_list("id", flat=True),
                status__in=active_statuses,
            ).exists()
            if existing:
                raise serializers.ValidationError(
                    {
                        "detail": _(
                            "You already have an active researcher application. "
                            "Please wait for it to be processed before submitting a new one.",
                        ),
                    },
                )
        return attrs

    def create(
        self: "ResearcherApplicationCreateSerializer",
        validated_data: dict,
    ) -> ResearcherApplication:
        """Create researcher application with the current user."""
        request = self.context.get("request")
        validated_data["user"] = request.user
        return super().create(validated_data)


class ServiceApplicationListSerializer(serializers.ModelSerializer):
    """Serializer for listing user's service applications.

    Generic serializer for list views with basic fields and status.
    """

    status = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = ResearcherApplication
        fields = [
            "id",
            "application_number",
            "status",
            "reason",
            "terms_accepted",
            "proof_document",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_status(
        self: "ServiceApplicationListSerializer",
        obj: "ResearcherApplication",
    ) -> str | None:
        """Get status from workflow instance."""
        return obj.workflow_status


class ResearcherApplicationDetailSerializer(serializers.ModelSerializer):
    """Serializer for viewing researcher application details.

    Includes full application details with service instruction information.
    """

    status = serializers.SerializerMethodField()
    service_instruction_text_en = serializers.CharField(
        source="service_instruction.text_en",
        read_only=True,
    )
    service_instruction_text_ar = serializers.CharField(
        source="service_instruction.text_ar",
        read_only=True,
    )

    class Meta:
        """Meta options."""

        model = ResearcherApplication
        fields = [
            "id",
            "application_number",
            "status",
            "reason",
            "terms_accepted",
            "proof_document",
            "service_instruction",
            "service_instruction_text_en",
            "service_instruction_text_ar",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_status(
        self: "ResearcherApplicationDetailSerializer",
        obj: "ResearcherApplication",
    ) -> str | None:
        """Get status from workflow instance."""
        return obj.workflow_status
