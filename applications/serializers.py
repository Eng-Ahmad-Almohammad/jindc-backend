"""Serializers for the applications app."""

from typing import Any

from django.db import transaction
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from applications.models import (
    Department,
    Directorate,
    ExternalEntityExcelApplication,
    ExternalEntityExcelFilledFile,
    ExternalEntityExcelTemplateFile,
    RequestDataApplication,
    RequestDataApplicationOutput,
    RequestDataApplicationOutputAttachment,
    ResearcherApplication,
)
from cms.service_instructions.models import ServiceChoices, ServiceInstruction
from identity.models import Role, User
from utils.exceptions import FileSizeExceededError, InvalidFileTypeError
from utils.file import validate_file_by_size_and_mime_type


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User model."""

    class Meta:
        """Meta options."""

        model = User
        fields = ["email", "full_name", "phone_number"]
        read_only_fields = ["id"]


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
    """Serializer for listing researcher applications (includes application_type for unified list)."""

    status = serializers.SerializerMethodField()
    application_type = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = ResearcherApplication
        fields = [
            "id",
            "application_number",
            "application_type",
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

    def get_application_type(
        self: "ServiceApplicationListSerializer",
        obj: "ResearcherApplication",
    ) -> str:
        """Get application type."""
        return "researcher"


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

    created_by = serializers.SerializerMethodField()
    application_type = serializers.SerializerMethodField()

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
            "created_by",
            "application_type",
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

    def get_application_type(
        self: "ResearcherApplicationDetailSerializer",
        obj: "ResearcherApplication",
    ) -> str:
        """Get application type."""
        return "researcher"

    def get_created_by(
        self: "ResearcherApplicationDetailSerializer",
        obj: "ResearcherApplication",
    ) -> User | None:
        """Get created by from user."""
        if obj.user:
            return UserSerializer(obj.user).data
        return None


class RequestDataApplicationCreateSerializer(serializers.ModelSerializer):
    """Create serializer for request data applications."""

    terms_accepted = serializers.BooleanField(
        required=True,
        help_text=_("Whether the user has accepted the service terms."),
    )

    class Meta:
        """Meta options."""

        model = RequestDataApplication
        fields = [
            "details",
            "reason",
            "directorate",
            "terms_accepted",
            "service_instruction",
        ]

    def validate_terms_accepted(
        self: "RequestDataApplicationCreateSerializer",
        value: bool,
    ) -> bool:
        """Ensure terms are accepted."""
        if not value:
            raise serializers.ValidationError(
                _("You must accept the service terms to submit an application."),
            )
        return value

    def validate_service_instruction(
        self: "RequestDataApplicationCreateSerializer",
        value: ServiceInstruction,
    ) -> ServiceInstruction:
        """Validate that the service instruction is for the statistical data request service."""
        if not value:
            raise serializers.ValidationError(
                _("Service instruction is required."),
            )
        if value.service != ServiceChoices.STATISTICAL_DATA_REQUEST:
            raise serializers.ValidationError(
                _(
                    "Service instruction must be for the Statistical Data Request service.",
                ),
            )
        return value

    def validate_directorate(
        self: "RequestDataApplicationCreateSerializer",
        value: "Directorate",
    ) -> "Directorate":
        """Ensure the directorate is active."""
        if not value.is_active:
            raise serializers.ValidationError(
                _("The selected directorate must be active."),
                code="directorate_inactive",
            )
        return value

    def validate(self: "RequestDataApplicationCreateSerializer", attrs: dict) -> dict:
        """Validate that the user has fewer than 3 active request data applications."""
        request = self.context.get("request")
        if request and request.user:
            from django.contrib.contenttypes.models import ContentType

            from workflow.models import WorkflowExecutionStatusChoices, WorkflowInstance

            active_statuses = [
                WorkflowExecutionStatusChoices.SUBMITTED,
                WorkflowExecutionStatusChoices.ACTIVE,
                WorkflowExecutionStatusChoices.PAUSED,
            ]
            content_type = ContentType.objects.get_for_model(RequestDataApplication)
            active_count = WorkflowInstance.objects.filter(
                content_type=content_type,
                object_id__in=RequestDataApplication.objects.filter(
                    user=request.user,
                ).values_list("id", flat=True),
                status__in=active_statuses,
            ).count()
            if active_count >= 3:
                raise serializers.ValidationError(
                    {
                        "detail": _(
                            "You can have at most 3 active request data applications. "
                            "Please wait for one to be processed before submitting a new one.",
                        ),
                    },
                )
        return attrs

    def create(
        self: "RequestDataApplicationCreateSerializer",
        validated_data: dict,
    ) -> RequestDataApplication:
        """Create request data application with the current user."""
        request = self.context.get("request")
        validated_data["user"] = request.user
        return super().create(validated_data)


class RequestDataApplicationListSerializer(serializers.ModelSerializer):
    """Serializer for listing request data applications (includes application_type for unified list)."""

    status = serializers.SerializerMethodField()
    application_type = serializers.SerializerMethodField()
    # Return the translated human label from `choices` (e.g. "research" -> "Research").
    reason = serializers.CharField(source="get_reason_display", read_only=True)
    directorate_name_en = serializers.CharField(
        source="directorate.name_en",
        read_only=True,
    )
    directorate_name_ar = serializers.CharField(
        source="directorate.name_ar",
        read_only=True,
    )

    class Meta:
        """Meta options."""

        model = RequestDataApplication
        fields = [
            "id",
            "application_number",
            "application_type",
            "status",
            "details",
            "reason",
            "directorate",
            "directorate_name_en",
            "directorate_name_ar",
            "terms_accepted",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_status(
        self: "RequestDataApplicationListSerializer",
        obj: RequestDataApplication,
    ) -> str | None:
        """Get status from workflow instance."""
        return obj.workflow_status

    def get_application_type(
        self: "RequestDataApplicationListSerializer",
        obj: RequestDataApplication,
    ) -> str:
        """Get application type."""
        return "request_data"


class RequestDataOutputAttachmentSerializer(serializers.ModelSerializer):
    """Serializer for output attachments (read-only)."""

    class Meta:
        """Meta options."""

        model = RequestDataApplicationOutputAttachment
        fields = ["id", "file", "created_at"]
        read_only_fields = fields


class RequestDataOutputSerializer(serializers.ModelSerializer):
    """Serializer for request data application output (read-only)."""

    attachments = RequestDataOutputAttachmentSerializer(many=True, read_only=True)

    class Meta:
        """Meta options."""

        model = RequestDataApplicationOutput
        fields = ["id", "output_text", "attachments", "created_at", "updated_at"]
        read_only_fields = fields


class RequestDataApplicationDetailSerializer(serializers.ModelSerializer):
    """Serializer for viewing request data application details."""

    status = serializers.SerializerMethodField()
    service_instruction_text_en = serializers.CharField(
        source="service_instruction.text_en",
        read_only=True,
    )
    service_instruction_text_ar = serializers.CharField(
        source="service_instruction.text_ar",
        read_only=True,
    )
    created_by = serializers.SerializerMethodField()
    # Return the translated human label from `choices` (e.g. "research" -> "Research").
    reason = serializers.CharField(source="get_reason_display", read_only=True)
    directorate_name_en = serializers.CharField(
        source="directorate.name_en",
        read_only=True,
    )
    directorate_name_ar = serializers.CharField(
        source="directorate.name_ar",
        read_only=True,
    )
    department_name_en = serializers.CharField(
        source="department.name_en",
        read_only=True,
        default=None,
    )
    department_name_ar = serializers.CharField(
        source="department.name_ar",
        read_only=True,
        default=None,
    )
    output = serializers.SerializerMethodField()
    application_type = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = RequestDataApplication
        fields = [
            "id",
            "application_number",
            "status",
            "details",
            "reason",
            "directorate",
            "directorate_name_en",
            "directorate_name_ar",
            "department",
            "department_name_en",
            "department_name_ar",
            "terms_accepted",
            "service_instruction",
            "service_instruction_text_en",
            "service_instruction_text_ar",
            "output",
            "application_type",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_status(
        self: "RequestDataApplicationDetailSerializer",
        obj: RequestDataApplication,
    ) -> str | None:
        """Get status from workflow instance."""
        return obj.workflow_status

    def get_application_type(
        self: "RequestDataApplicationDetailSerializer",
        obj: RequestDataApplication,
    ) -> str:
        """Get application type."""
        return "request_data"

    def get_output(
        self: "RequestDataApplicationDetailSerializer",
        obj: RequestDataApplication,
    ) -> dict | None:
        """Return output only when it has been published (after final approval)."""
        output = getattr(obj, "output", None)
        if output is None:
            return None
        if not output.is_published:
            return None
        return RequestDataOutputSerializer(output).data

    def get_created_by(
        self: "RequestDataApplicationDetailSerializer",
        obj: RequestDataApplication,
    ) -> dict | None:
        """Get created by from user."""
        if obj.user:
            return UserSerializer(obj.user).data
        return None


class RequestDataApplicationEmployeeDetailSerializer(
    RequestDataApplicationDetailSerializer,
):
    """Employee-facing detail serializer that always shows the output (even before publish)."""

    output = RequestDataOutputSerializer(read_only=True)


class DirectorateListSerializer(serializers.ModelSerializer):
    """Public list serializer for directorates (id and names only)."""

    class Meta:
        """Meta options."""

        model = Directorate
        fields = ["id", "name_ar", "name_en"]


class DirectorateSerializer(serializers.ModelSerializer):
    """Serializer for Directorate model (admin CRUD)."""

    name_ar = serializers.CharField(
        validators=[
            UniqueValidator(
                queryset=Directorate.objects.all(),
                message=_("A directorate with this Arabic name already exists."),
            ),
        ],
    )
    name_en = serializers.CharField(
        validators=[
            UniqueValidator(
                queryset=Directorate.objects.all(),
                message=_("A directorate with this English name already exists."),
            ),
        ],
    )

    class Meta:
        """Meta options."""

        model = Directorate
        fields = [
            "id",
            "name_ar",
            "name_en",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class DepartmentListSerializer(serializers.ModelSerializer):
    """Public list serializer for departments (id, names, directorate summary)."""

    directorate = DirectorateListSerializer(read_only=True)

    class Meta:
        """Meta options."""

        model = Department
        fields = ["id", "directorate", "name_ar", "name_en"]


class DepartmentSerializer(serializers.ModelSerializer):
    """Serializer for Department model (admin CRUD)."""

    class Meta:
        """Meta options."""

        model = Department
        fields = [
            "id",
            "directorate",
            "name_ar",
            "name_en",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
        # Disable DRF auto-generated UniqueTogetherValidator so we can control
        # uniqueness error messages in validate().
        validators = []

    def validate_directorate(
        self: "DepartmentSerializer",
        value: Directorate,
    ) -> Directorate:
        """Ensure the directorate is active; only active directorates can have new departments."""
        if not value.is_active:
            raise serializers.ValidationError(
                _(
                    "The selected directorate must be active to create or assign a department to it.",
                ),
                code="directorate_inactive",
            )
        return value

    def validate(
        self: "DepartmentSerializer",
        attrs: dict,
    ) -> dict:
        """Validate the department data.

        Ensure the department's directorate is active; do not allow activating a department when
        its directorate is inactive. Also enforce unique department names per directorate
        with controlled error messages.
        """
        instance = getattr(self, "instance", None)
        directorate = (
            attrs.get("directorate")
            if instance is None
            else attrs.get("directorate", instance.directorate)
        )
        if not directorate:
            return attrs
        if not directorate.is_active:
            if attrs.get("is_active") is True:
                raise serializers.ValidationError(
                    {
                        "is_active": _(
                            "A department cannot be activated while its directorate is inactive.",
                        ),
                    },
                    code="directorate_inactive",
                )
            raise serializers.ValidationError(
                {
                    "directorate": _(
                        "The selected directorate must be active to create or assign a department to it.",
                    ),
                },
                code="directorate_inactive",
            )

        name_en = (
            attrs.get("name_en")
            if instance is None
            else attrs.get("name_en", instance.name_en)
        )
        name_ar = (
            attrs.get("name_ar")
            if instance is None
            else attrs.get("name_ar", instance.name_ar)
        )

        existing_departments = Department.objects.filter(directorate=directorate)
        if instance is not None:
            existing_departments = existing_departments.exclude(pk=instance.pk)

        errors: dict[str, str] = {}
        if name_en and existing_departments.filter(name_en=name_en).exists():
            errors["name_en"] = _(
                "A department with this English name already exists in the selected directorate.",
            )
        if name_ar and existing_departments.filter(name_ar=name_ar).exists():
            errors["name_ar"] = _(
                "A department with this Arabic name already exists in the selected directorate.",
            )
        if errors:
            raise serializers.ValidationError(errors, code="unique")

        return attrs


_EXCEL_WORKFLOW_ALLOWED_TYPES = ["CSV", "XLS", "XLSX"]
_EXTERNAL_ENTITY_TEMPLATE_MAX_TOTAL_BYTES = 100 * 1024 * 1024


class LiaisonOfficerRoleSerializer(serializers.ModelSerializer):
    """Minimal role shape for liaison-officer pickers."""

    class Meta:
        """Meta options."""

        model = Role
        fields = ["id", "name", "name_ar"]
        read_only_fields = fields


class ExternalEntityExcelTemplateFileSerializer(serializers.ModelSerializer):
    """Read-only template file row."""

    class Meta:
        """Meta options."""

        model = ExternalEntityExcelTemplateFile
        fields = ["id", "file", "created_at"]
        read_only_fields = fields


class ExternalEntityExcelFilledFileSerializer(serializers.ModelSerializer):
    """Read-only filled file row."""

    class Meta:
        """Meta options."""

        model = ExternalEntityExcelFilledFile
        fields = ["id", "file", "created_at"]
        read_only_fields = fields


class ExternalEntityExcelApplicationCreateSerializer(serializers.ModelSerializer):
    """Create external-entity Excel workflow application (employee)."""

    template_files = serializers.ListField(
        child=serializers.FileField(),
        min_length=1,
        max_length=20,
        write_only=True,
    )
    liaison_officer_role = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.filter(
            is_liaison_officer=True,
            is_active=True,
        ),
    )

    class Meta:
        """Meta options."""

        model = ExternalEntityExcelApplication
        fields = [
            "note",
            "directorate",
            "liaison_officer_role",
            "template_files",
        ]

    def validate_directorate(
        self: "ExternalEntityExcelApplicationCreateSerializer",
        value: Directorate,
    ) -> Directorate:
        """Ensure the directorate is active."""
        if not value.is_active:
            raise serializers.ValidationError(
                _("The selected directorate must be active."),
                code="directorate_inactive",
            )
        return value

    def validate_template_files(
        self: "ExternalEntityExcelApplicationCreateSerializer",
        value: list,
    ) -> list:
        """Validate Excel/CSV types, per-file size, and aggregate size."""
        total = 0
        for f in value:
            try:
                validate_file_by_size_and_mime_type(
                    file=f,
                    max_size_mb=100,
                    allowed_types=_EXCEL_WORKFLOW_ALLOWED_TYPES,
                )
            except FileSizeExceededError as e:
                raise serializers.ValidationError(
                    _("File %(name)s: %(message)s")
                    % {"name": getattr(f, "name", "?"), "message": str(e)},
                    code="max_file_size",
                )
            except InvalidFileTypeError as e:
                raise serializers.ValidationError(
                    _("File %(name)s: %(message)s")
                    % {"name": getattr(f, "name", "?"), "message": str(e)},
                    code="invalid_file_type",
                )
            total += getattr(f, "size", 0) or 0
        if total > _EXTERNAL_ENTITY_TEMPLATE_MAX_TOTAL_BYTES:
            raise serializers.ValidationError(
                _("Total size of template files must not exceed 100 MB."),
                code="template_files_total_size",
            )
        return value

    @transaction.atomic
    def create(
        self: "ExternalEntityExcelApplicationCreateSerializer",
        validated_data: dict,
    ) -> ExternalEntityExcelApplication:
        """Create application and template file rows."""
        template_files = validated_data.pop("template_files")
        request = self.context.get("request")
        validated_data["user"] = request.user
        application = super().create(validated_data)
        for uploaded in template_files:
            ExternalEntityExcelTemplateFile.objects.create(
                application=application,
                file=uploaded,
            )
        return application


class ExternalEntityExcelApplicationEmployeeDetailSerializer(
    serializers.ModelSerializer,
):
    """Employee workflow detail for an external-entity Excel application."""

    status = serializers.SerializerMethodField()
    created_by = UserSerializer(source="user", read_only=True)
    directorate = DirectorateListSerializer(read_only=True)
    liaison_officer_role = LiaisonOfficerRoleSerializer(read_only=True)
    template_files = ExternalEntityExcelTemplateFileSerializer(
        many=True,
        read_only=True,
    )
    filled_files = ExternalEntityExcelFilledFileSerializer(many=True, read_only=True)
    application_type = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = ExternalEntityExcelApplication
        fields = [
            "id",
            "application_number",
            "status",
            "note",
            "directorate",
            "liaison_officer_role",
            "template_files",
            "filled_files",
            "application_type",
            "created_by",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_status(
        self: "ExternalEntityExcelApplicationEmployeeDetailSerializer",
        obj: ExternalEntityExcelApplication,
    ) -> str | None:
        """Workflow instance status."""
        return obj.workflow_status

    def get_application_type(
        self: "ExternalEntityExcelApplicationEmployeeDetailSerializer",
        obj: ExternalEntityExcelApplication,
    ) -> str:
        """Discriminator for clients."""
        return "external_entity_excel"
