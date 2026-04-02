"""Serializers for workflow app."""

from typing import Any

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from workflow.models import (
    Action,
    ActionExecution,
    ActionStatusChoices,
    ActionTypeChoices,
    ContentWorkflowMapping,
    Step,
    StepExecution,
    Workflow,
    WorkflowAudit,
    WorkflowInstance,
    WorkflowStepDeadlineConfig,
)

_EEE_LIAISON_STEP = "External Entity Excel Liaison Officer Review"
_EEE_DATA_AUDITOR_STEP = "External Entity Excel Data Auditor Review"
_EEE_FILLED_MAX_TOTAL_BYTES = 100 * 1024 * 1024


class WorkflowSerializer(serializers.ModelSerializer):
    """Serializer for workflow."""

    class Meta:
        """Meta options."""

        model = Workflow
        fields = [
            "id",
            "name_ar",
            "name_en",
            "active",
            "version",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "version", "active"]


class StepSerializer(serializers.ModelSerializer):
    """Serializer for step."""

    action_count = serializers.IntegerField(read_only=True)

    class Meta:
        """Meta options."""

        model = Step
        fields = [
            "id",
            "workflow",
            "name_ar",
            "name_en",
            "is_initial",
            "role",
            "x_position",
            "y_position",
            "action_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "action_count", "created_at", "updated_at"]

    def validate_workflow(self: "StepSerializer", value: "Workflow") -> "Workflow":
        """Prevent changing workflow on update."""
        if self.instance and self.instance.workflow_id != value.id:
            raise serializers.ValidationError(
                _("Cannot change workflow after step creation."),
            )
        return value

    def validate_is_initial(self: "StepSerializer", value: bool) -> bool:
        """Validate that only one step can be initial per workflow."""
        if value:  # If setting as initial step
            workflow_id = (
                self.initial_data.get("workflow")
                if not self.instance
                else self.instance.workflow_id
            )

            if self.instance:
                # For updates, check if any other step in the same workflow is initial
                existing_initial = (
                    Step.objects.filter(workflow_id=workflow_id, is_initial=True)
                    .exclude(id=self.instance.id)
                    .exists()
                )
            else:
                # For creation, check if any step in the workflow is already initial
                existing_initial = Step.objects.filter(
                    workflow_id=workflow_id,
                    is_initial=True,
                ).exists()

            if existing_initial:
                raise serializers.ValidationError(
                    _(
                        "Only one step can be initial per workflow. Please set another step as non-initial first.",
                    ),
                )

        return value

    def create(self: "StepSerializer", validated_data: dict) -> Step:
        """Override create to handle initial step logic."""
        # Create the step first
        instance = super().create(validated_data)

        # Only after successful creation, set other steps to not initial
        if validated_data.get("is_initial"):
            workflow_id = validated_data["workflow"].id
            Step.objects.filter(workflow_id=workflow_id, is_initial=True).exclude(
                id=instance.id,
            ).update(is_initial=False)

        return instance

    def update(self: "StepSerializer", instance: Step, validated_data: dict) -> Step:
        """Override update to handle initial step logic."""
        # Update the step first
        updated_instance = super().update(instance, validated_data)

        # Only after successful update, set other steps to not initial
        if validated_data.get("is_initial"):
            Step.objects.filter(
                workflow_id=instance.workflow_id,
                is_initial=True,
            ).exclude(id=instance.id).update(is_initial=False)

        return updated_instance


class ActionSerializer(serializers.ModelSerializer):
    """Serializer for action."""

    class Meta:
        """Meta options."""

        model = Action
        fields = [
            "id",
            "name_ar",
            "name_en",
            "action_type",
            "status",
            "step",
            "next_step",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class ActionExecutionSerializer(serializers.ModelSerializer):
    """Serializer for action execution (frozen snapshot)."""

    next_step_id = serializers.CharField(
        source="next_step.id",
        read_only=True,
        allow_null=True,
    )
    payload_capabilities = serializers.SerializerMethodField()
    payload_required_fields = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = ActionExecution
        fields = [
            "id",
            "action_name_en",
            "action_name_ar",
            "action_type",
            "action_status",
            "next_step_id",
            "payload_capabilities",
            "payload_required_fields",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_payload_capabilities(  # noqa: C901
        self: "ActionExecutionSerializer",
        obj: ActionExecution,
    ) -> list[str]:
        """Return list of payload capabilities for this action (request-data only).

        Example values:
        - ["can_change_directorate"]
        - ["requires_department"]
        - ["can_submit_output"]
        - [] (default / not applicable)
        """
        instance = self.context.get("workflow_instance")
        if not instance:
            return []

        if instance.content_type.model == "externalentityexcelapplication":
            step_execution = obj.step
            if not step_execution:
                return []
            current_step_name = step_execution.step_name_en or (
                step_execution.step.name_en if step_execution.step else ""
            )
            if (
                current_step_name == _EEE_LIAISON_STEP
                and obj.action_type == ActionTypeChoices.STEP
                and obj.action_status == ActionStatusChoices.APPROVED
                and obj.next_step
            ):
                next_step_name = obj.next_step.step_name_en or (
                    obj.next_step.step.name_en if obj.next_step.step else ""
                )
                if next_step_name == _EEE_DATA_AUDITOR_STEP:
                    return ["can_submit_filled_excel"]
            return []

        # Only apply capabilities for request data applications
        if instance.content_type.model != "requestdataapplication":
            return []

        # Use the frozen step name on StepExecution; fall back to live Step if needed
        step_execution = obj.step
        if not step_execution:
            return []
        current_step_name = step_execution.step_name_en or (
            step_execution.step.name_en if step_execution.step else ""
        )

        capabilities: list[str] = []

        # Technical Assistant Review: allow changing directorate on approve action
        if (
            current_step_name == "Technical Assistant Review"
            and obj.action_type == ActionTypeChoices.STEP
            and obj.action_status == ActionStatusChoices.APPROVED
        ):
            capabilities.append("can_change_directorate")

        # Directorate Manager Review: can submit department on approve to Department Manager
        if (
            current_step_name == "Directorate Manager Review"
            and obj.action_type == ActionTypeChoices.STEP
            and obj.action_status == ActionStatusChoices.APPROVED
            and obj.next_step
        ):
            next_step_name = obj.next_step.step_name_en or (
                obj.next_step.step.name_en if obj.next_step.step else ""
            )
            if next_step_name == "Department Manager Review":
                capabilities.append("can_submit_department")

        # Department Manager Review: can submit output on approve to Directorate Manager Final
        if (
            current_step_name == "Department Manager Review"
            and obj.action_type == ActionTypeChoices.STEP
            and obj.action_status == ActionStatusChoices.APPROVED
            and obj.next_step
        ):
            next_step_name = obj.next_step.step_name_en or (
                obj.next_step.step.name_en if obj.next_step.step else ""
            )
            if next_step_name == "Directorate Manager Final Review":
                capabilities.append("can_submit_output")

        return capabilities

    def get_payload_required_fields(
        self: "ActionExecutionSerializer",
        obj: ActionExecution,
    ) -> list[str]:
        """Return list of payload field names required/relevant for this action.

        Currently used only for Request Data workflow:
        - If capabilities include "can_submit_output" → ["output_text", "output_attachments"].
        - Otherwise, [].
        """
        instance = self.context.get("workflow_instance")
        if not instance:
            return []

        capabilities = self.get_payload_capabilities(obj)
        if "can_submit_output" in capabilities:
            return ["output_text", "output_attachments"]
        if "can_submit_filled_excel" in capabilities:
            return ["filled_excel_files"]
        return []

    def validate(self: "ActionSerializer", data: dict) -> dict:
        """Validate that next_step is not the same as step."""
        step = data.get("step")
        next_step = data.get("next_step")

        # Check for circular reference
        if next_step and step and next_step == step:
            raise serializers.ValidationError(
                {
                    "next_step": (
                        _(
                            "Next step cannot be the same as the current step. This would create a circular reference.",
                        ),
                    ),
                },
            )

        return data


class ContentWorkflowMappingSerializer(serializers.ModelSerializer):
    """Serializer for content workflow mapping."""

    content_type_display = serializers.CharField(
        source="get_content_type_display",
        read_only=True,
        help_text=_("Human-readable content type name"),
    )
    workflow_name_en = serializers.CharField(
        source="workflow.name_en",
        read_only=True,
    )
    workflow_name_ar = serializers.CharField(
        source="workflow.name_ar",
        read_only=True,
    )

    class Meta:
        """Meta options."""

        model = ContentWorkflowMapping
        fields = [
            "id",
            "content_type",
            "content_type_display",
            "workflow",
            "workflow_name_en",
            "workflow_name_ar",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "content_type",
            "content_type_display",
            "workflow_name_en",
            "workflow_name_ar",
            "created_at",
            "updated_at",
        ]

    def validate_workflow(
        self: "ContentWorkflowMappingSerializer",
        value: Workflow,
    ) -> Workflow:
        """Validate that workflow is active."""
        if not value.active:
            raise serializers.ValidationError(
                _(
                    "Cannot assign an inactive workflow. Please activate the workflow first.",
                ),
            )
        return value


class WorkflowInstanceListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for review pool."""

    content_type_display = serializers.SerializerMethodField()
    content_name_en = serializers.SerializerMethodField()
    content_name_ar = serializers.SerializerMethodField()
    application_number = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = WorkflowInstance
        fields = [
            "id",
            "content_type",
            "content_type_display",
            "object_id",
            "application_number",
            "content_name_en",
            "content_name_ar",
            "workflow",
            "current_step",
            "status",
            "assignment_status",
            "submitted_at",
            "submitted_by",
            "last_activity",
        ]
        read_only_fields = fields

    def get_content_type_display(
        self: "WorkflowInstanceListSerializer",
        obj: WorkflowInstance,
    ) -> str:
        """Get content type display name.

        For ContentNode, returns the actual type (topic, section, folder).
        For other content types, returns the model name.
        """
        content_type_model = obj.content_type.model

        # If it's a ContentNode, get the actual type (topic, section, folder)
        if content_type_model == "contentnode":
            content = obj.content_object
            if content and hasattr(content, "type"):
                return content.type
            # Fallback if content object not available
            return content_type_model

        # For other content types, return the model name
        return content_type_model

    def get_content_name_en(
        self: "WorkflowInstanceListSerializer",
        obj: WorkflowInstance,
    ) -> str | None:
        """Get English name from content object."""
        content = obj.content_object
        if not content:
            return None
        return getattr(content, "name_en", None)

    def get_content_name_ar(
        self: "WorkflowInstanceListSerializer",
        obj: WorkflowInstance,
    ) -> str | None:
        """Get Arabic name from content object."""
        content = obj.content_object
        if not content:
            return None
        return getattr(content, "name_ar", None)

    def get_application_number(
        self: "WorkflowInstanceListSerializer",
        obj: WorkflowInstance,
    ) -> str | None:
        """Get application_number from content object if present."""
        content = obj.content_object
        if not content:
            return None
        return getattr(content, "application_number", None)


class WorkflowInstanceSerializer(serializers.ModelSerializer):
    """Full serializer for workflow instance."""

    class Meta:
        """Meta options."""

        model = WorkflowInstance
        fields = [
            "id",
            "content_type",
            "object_id",
            "workflow",
            "workflow_version",
            "current_step",
            "status",
            "started_at",
            "completed_at",
            "published_at",
            "submitted_by",
            "submitted_at",
            "assigned_to",
            "assigned_at",
            "assignment_status",
            "metadata",
            "priority",
            "last_activity",
        ]
        read_only_fields = fields


class WorkflowAuditNoteSerializer(serializers.ModelSerializer):
    """Serializer for workflow audit notes."""

    action_type_display = serializers.CharField(
        source="get_action_type_display",
        read_only=True,
    )
    actor_name = serializers.CharField(
        source="actor.full_name",
        read_only=True,
    )

    class Meta:
        """Meta options."""

        model = WorkflowAudit
        fields = [
            "id",
            "action_type",
            "action_type_display",
            "notes",
            "actor_name",
            "timestamp",
        ]
        read_only_fields = fields


class WorkflowReviewDetailSerializer(serializers.ModelSerializer):
    """Full serializer for review details - includes content object."""

    content_object_detail = serializers.SerializerMethodField()
    content_type_display = serializers.SerializerMethodField()
    notes = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = WorkflowInstance
        fields = [
            # Workflow info
            "id",
            "workflow",
            "workflow_version",
            "current_step",
            "status",
            # Assignment info
            "assigned_to",
            "assignment_status",
            "assigned_at",
            # Submission info
            "submitted_by",
            "submitted_at",
            "started_at",
            "completed_at",
            "published_at",
            # Content detail
            "content_type",
            "content_type_display",
            "object_id",
            "content_object_detail",
            # Notes
            "notes",
            "last_activity",
        ]
        read_only_fields = fields

    def get_content_type_display(
        self: "WorkflowReviewDetailSerializer",
        obj: WorkflowInstance,
    ) -> str:
        """Get content type display name.

        For ContentNode, returns the actual type (topic, section, folder).
        For other content types, returns the model name.
        """
        content_type_model = obj.content_type.model

        # If it's a ContentNode, get the actual type (topic, section, folder)
        if content_type_model == "contentnode":
            content = obj.content_object
            if content and hasattr(content, "type"):
                return content.type
            # Fallback if content object not available
            return content_type_model

        # For other content types, return the model name
        return content_type_model

    def get_notes(
        self: "WorkflowReviewDetailSerializer",
        obj: WorkflowInstance,
    ) -> list[dict[str, Any]]:
        """Get all notes for this workflow instance."""
        notes = (
            WorkflowAudit.objects.filter(
                workflow_instance=obj,
                notes__isnull=False,
            )
            .exclude(notes="")
            .order_by("timestamp")
        )
        return WorkflowAuditNoteSerializer(notes, many=True).data

    def get_content_object_detail(
        self: "WorkflowReviewDetailSerializer",
        obj: WorkflowInstance,
    ) -> dict[str, Any] | None:
        """Serialize content object based on type."""
        content = obj.content_object
        if not content:
            return None

        content_type = obj.content_type.model

        # Import serializers dynamically to avoid circular imports
        if content_type == "kpi":
            from kpi.serializers import KPIAdminDetailSerializer

            return KPIAdminDetailSerializer(content).data

        elif content_type == "kpiwithtrends":
            from kpi.serializers import KPIWithTrendsDetailSerializer

            return KPIWithTrendsDetailSerializer(content).data

        elif content_type == "dataset":
            from superset_integration.serializers import DatasetDetailSerializer

            return DatasetDetailSerializer(content).data

        elif content_type == "dashboard":
            from superset_integration.serializers import DashboardDetailSerializer

            return DashboardDetailSerializer(content).data

        elif content_type == "contentnode":
            from content.serializers import ContentNodeDetailSerializer

            return ContentNodeDetailSerializer(content).data

        elif content_type == "researcherapplication":
            from applications.serializers import ResearcherApplicationDetailSerializer

            return ResearcherApplicationDetailSerializer(content).data

        elif content_type == "requestdataapplication":
            from applications.serializers import RequestDataApplicationEmployeeDetailSerializer

            return RequestDataApplicationEmployeeDetailSerializer(content).data

        elif content_type == "externalentityexcelapplication":
            from applications.serializers import ExternalEntityExcelApplicationEmployeeDetailSerializer

            return ExternalEntityExcelApplicationEmployeeDetailSerializer(content).data

        # Fallback for unknown types
        return {"id": str(content.id), "type": content_type}


class WorkflowAssignedDetailSerializer(WorkflowReviewDetailSerializer):
    """Full serializer for assigned workflow details with available actions."""

    available_actions = serializers.SerializerMethodField()

    class Meta(WorkflowReviewDetailSerializer.Meta):
        """Meta options."""

        fields = WorkflowReviewDetailSerializer.Meta.fields + [
            "available_actions",
        ]
        read_only_fields = fields

    def get_available_actions(
        self: "WorkflowAssignedDetailSerializer",
        obj: WorkflowInstance,
    ) -> list[dict[str, Any]]:
        """Return available actions for current step (frozen ActionExecution snapshots)."""
        from workflow.services import get_available_actions

        action_executions = get_available_actions(obj)
        return ActionExecutionSerializer(
            action_executions,
            many=True,
            context={"workflow_instance": obj},
        ).data


class WorkflowAssignedDetailWithAuditSerializer(WorkflowReviewDetailSerializer):
    """Workflow details with audit trail (no available_actions)."""

    audit_logs = serializers.SerializerMethodField()

    class Meta(WorkflowReviewDetailSerializer.Meta):
        """Meta options."""

        fields = WorkflowReviewDetailSerializer.Meta.fields + [
            "audit_logs",
        ]
        read_only_fields = fields

    def get_audit_logs(
        self: "WorkflowAssignedDetailWithAuditSerializer",
        obj: WorkflowInstance,
    ) -> list[dict[str, Any]]:
        """Return audit logs for this workflow instance (newest first)."""
        logs = getattr(obj, "audit_logs", None)
        qs = (
            logs.all()
            if logs is not None
            else WorkflowAudit.objects.filter(workflow_instance=obj)
        )
        qs = qs.select_related(
            "actor",
            "action_execution",
            "target_step",
            "workflow_instance",
            "workflow_instance__submitted_by",
        ).prefetch_related("action_execution__next_step")
        return WorkflowAuditLogSerializer(qs.order_by("-timestamp"), many=True).data


class RequestDataOutputPayloadSerializer(serializers.Serializer):
    """Validates Department Manager step payload: output_text and output_attachments."""

    output_text = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=50000,
        help_text=_("Optional text output from the Department Manager."),
    )
    output_attachments = serializers.ListField(
        child=serializers.FileField(),
        required=False,
        allow_empty=True,
        max_length=10,
        help_text=_("Optional list of output files (max 10, 100MB each)."),
    )

    def validate_output_attachments(
        self: "RequestDataOutputPayloadSerializer",
        value: list,
    ) -> list:
        """Validate each file: type (PDF, images, DOC, XLS, CSV) and size (max 100MB)."""
        from utils.exceptions import FileSizeExceededError, InvalidFileTypeError
        from utils.file import validate_file_by_size_and_mime_type

        allowed_types = [
            "PDF",
            "JPEG",
            "JPG",
            "PNG",
            "DOC",
            "DOCX",
            "XLS",
            "XLSX",
            "CSV",
        ]
        for f in value:
            try:
                validate_file_by_size_and_mime_type(
                    file=f,
                    max_size_mb=100,
                    allowed_types=allowed_types,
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
        return value


class ExternalEntityExcelFilledPayloadSerializer(serializers.Serializer):
    """Validate liaison-step filled Excel uploads (aggregate size cap)."""

    filled_excel_files = serializers.ListField(
        child=serializers.FileField(),
        min_length=1,
        max_length=20,
    )

    def validate_filled_excel_files(
        self: "ExternalEntityExcelFilledPayloadSerializer",
        value: list,
    ) -> list:
        """Validate MIME/size per file and total aggregate (100 MB)."""
        from utils.exceptions import FileSizeExceededError, InvalidFileTypeError
        from utils.file import validate_file_by_size_and_mime_type

        allowed_types = ["XLS", "XLSX", "CSV"]
        total = 0
        for f in value:
            try:
                validate_file_by_size_and_mime_type(
                    file=f,
                    max_size_mb=100,
                    allowed_types=allowed_types,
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
        if total > _EEE_FILLED_MAX_TOTAL_BYTES:
            raise serializers.ValidationError(
                _("Total size of filled Excel files must not exceed 100 MB."),
                code="filled_total_size",
            )
        return value


class WorkflowActionSerializer(serializers.Serializer):
    """Serializer for workflow action requests.

    Note: action_id refers to ActionExecution ID (frozen snapshot),
    not the live Action ID.

    Optional payload fields for request-data-application workflow:
    - directorate_id: Technical Assistant may reassign directorate on approval.
    - department_id: Directorate Manager must choose department on approval to step 3.
    - output_text: Department Manager may provide text output on approval.
    - output_attachments: Department Manager may upload files on approval.
    """

    action_id = serializers.CharField(
        help_text=_("ActionExecution ID (frozen snapshot of the action)"),
    )
    notes = serializers.CharField(required=False, allow_blank=True)
    directorate_id = serializers.CharField(required=False, allow_blank=False)
    department_id = serializers.CharField(required=False, allow_blank=True)
    output_text = serializers.CharField(required=False, allow_blank=True)
    output_attachments = serializers.ListField(
        child=serializers.FileField(),
        required=False,
    )
    filled_excel_files = serializers.ListField(
        child=serializers.FileField(),
        required=False,
    )

    def validate(self: "WorkflowActionSerializer", attrs: dict) -> dict:  # noqa: C901
        """Run step-specific validations and output payload validation."""
        instance = self.context.get("workflow_instance")
        if instance and instance.content_type.model == "externalentityexcelapplication":
            from workflow.models import ActionExecution as ActionExecutionModel

            action_id = attrs.get("action_id")
            if action_id:
                action_execution = (
                    ActionExecutionModel.objects.filter(
                        id=action_id,
                        workflow=instance,
                        step=instance.current_step,
                    )
                    .select_related(
                        "step",
                        "next_step",
                        "step__step",
                        "next_step__step",
                    )
                    .first()
                )
                step_execution = instance.current_step
                current_step_name = (
                    step_execution.step_name_en if step_execution else ""
                )
                next_step_name = (
                    action_execution.next_step.step_name_en
                    if action_execution and action_execution.next_step
                    else ""
                )
                if (
                    current_step_name == _EEE_LIAISON_STEP
                    and next_step_name == _EEE_DATA_AUDITOR_STEP
                    and action_execution
                    and action_execution.action_type == ActionTypeChoices.STEP
                    and action_execution.action_status == ActionStatusChoices.APPROVED
                ):
                    filled = attrs.get("filled_excel_files") or []
                    if not filled:
                        raise serializers.ValidationError(
                            {
                                "filled_excel_files": _(
                                    "At least one filled Excel file is required for this action.",
                                ),
                            },
                            code="filled_excel_files_required",
                        )
                    payload_serializer = ExternalEntityExcelFilledPayloadSerializer(
                        data={"filled_excel_files": filled},
                        context=self.context,
                    )
                    payload_serializer.is_valid(raise_exception=True)

        if instance and instance.content_type.model == "requestdataapplication":
            from workflow.models import ActionExecution as ActionExecutionModel

            action_id = attrs.get("action_id")
            if action_id:
                action_execution = (
                    ActionExecutionModel.objects.filter(
                        id=action_id,
                        workflow=instance,
                        step=instance.current_step,
                    )
                    .select_related(
                        "step",
                        "next_step",
                        "step__step",
                        "next_step__step",
                    )
                    .first()
                )
                step_execution = instance.current_step
                current_step_name = (
                    step_execution.step_name_en if step_execution else ""
                )
                next_step_name = (
                    action_execution.next_step.step_name_en
                    if action_execution and action_execution.next_step
                    else ""
                )

                # Directorate Manager Review: department is required and must belong to the application's directorate
                if (
                    current_step_name == "Directorate Manager Review"
                    and action_execution
                    and action_execution.action_type == ActionTypeChoices.STEP
                    and action_execution.action_status == ActionStatusChoices.APPROVED
                    and next_step_name == "Department Manager Review"
                ):
                    from applications.models import Department  # Local import to avoid cycles

                    department_id = attrs.get("department_id")
                    if not department_id:
                        raise serializers.ValidationError(
                            {
                                "department_id": _(
                                    "This field is required when approving to the Department Manager step.",
                                ),
                            },
                            code="department_required",
                        )

                    application = instance.content_object
                    directorate_id = getattr(application, "directorate_id", None)
                    if (
                        not directorate_id
                        or not Department.objects.filter(
                            id=department_id,
                            directorate_id=directorate_id,
                            is_active=True,
                        ).exists()
                    ):
                        raise serializers.ValidationError(
                            {
                                "department_id": _(
                                    "Selected department must belong to the application's directorate and be active.",
                                ),
                            },
                            code="invalid_department_for_directorate",
                        )

                # Department Manager Review: output is required (text or at least one attachment)
                if (
                    current_step_name == "Department Manager Review"
                    and action_execution
                    and action_execution.action_type == ActionTypeChoices.STEP
                    and action_execution.action_status == ActionStatusChoices.APPROVED
                    and next_step_name == "Directorate Manager Final Review"
                    and not attrs.get("output_text")
                    and not attrs.get(
                        "output_attachments",
                    )
                ):
                    raise serializers.ValidationError(
                        {
                            "detail": _(
                                "You must provide either output_text or at least one attachment.",
                            ),
                        },
                        code="output_required",
                    )

        output_text = attrs.get("output_text", "")
        output_attachments = attrs.get("output_attachments", [])
        if output_text or output_attachments:
            payload_serializer = RequestDataOutputPayloadSerializer(
                data={
                    "output_text": output_text,
                    "output_attachments": output_attachments,
                },
                context=self.context,
            )
            payload_serializer.is_valid(raise_exception=True)

        filled_excel_files = attrs.get("filled_excel_files") or []
        if (
            filled_excel_files
            and instance
            and instance.content_type.model == "externalentityexcelapplication"
        ):
            payload_serializer = ExternalEntityExcelFilledPayloadSerializer(
                data={"filled_excel_files": filled_excel_files},
                context=self.context,
            )
            payload_serializer.is_valid(raise_exception=True)
        return attrs


class WorkflowAuditLogSerializer(serializers.ModelSerializer):
    """Serializer for workflow audit log with all data needed for frontend message generation.

    Provides all necessary fields for the frontend to:
    - Generate human-readable messages in English/Arabic
    - Display audit log entries in tables
    - Show actor information, action details, step information, and notes
    """

    actor_name = serializers.SerializerMethodField()
    actor_email = serializers.SerializerMethodField()
    action_name_en = serializers.SerializerMethodField()
    action_name_ar = serializers.SerializerMethodField()
    action_type_display = serializers.CharField(
        source="get_action_type_display",
        read_only=True,
    )
    action_execution_type = serializers.SerializerMethodField()
    action_execution_type_display = serializers.SerializerMethodField()
    action_execution_status = serializers.SerializerMethodField()
    action_execution_status_display = serializers.SerializerMethodField()
    step_name_en = serializers.SerializerMethodField()
    step_name_ar = serializers.SerializerMethodField()
    step_role_name_en = serializers.SerializerMethodField()
    step_role_name_ar = serializers.SerializerMethodField()
    next_step_name_en = serializers.SerializerMethodField()
    next_step_name_ar = serializers.SerializerMethodField()
    next_step_role_name_en = serializers.SerializerMethodField()
    next_step_role_name_ar = serializers.SerializerMethodField()
    is_actor_submitter = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = WorkflowAudit
        fields = [
            "id",
            "action_type",
            "action_type_display",
            "actor",
            "actor_name",
            "actor_email",
            "action_execution",
            "action_name_en",
            "action_name_ar",
            "action_execution_type",
            "action_execution_type_display",
            "action_execution_status",
            "action_execution_status_display",
            "target_step",
            "step_name_en",
            "step_name_ar",
            "step_role_name_en",
            "step_role_name_ar",
            "next_step_name_en",
            "next_step_name_ar",
            "next_step_role_name_en",
            "next_step_role_name_ar",
            "notes",
            "timestamp",
            "additional_data",
            "is_actor_submitter",
        ]
        read_only_fields = fields

    def get_actor_name(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get actor's full name."""
        if obj.actor:
            return obj.actor.full_name
        return None

    def get_actor_email(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get actor's email."""
        if obj.actor:
            return obj.actor.email
        return None

    def get_action_name_en(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get action name in English."""
        if obj.action_execution:
            return obj.action_execution.action_name_en
        return None

    def get_action_name_ar(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get action name in Arabic."""
        if obj.action_execution:
            return obj.action_execution.action_name_ar
        return None

    def get_action_execution_type(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get action execution type."""
        if obj.action_execution:
            return obj.action_execution.action_type
        return None

    def get_action_execution_type_display(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get action execution type display."""
        if obj.action_execution:
            return obj.action_execution.get_action_type_display()
        return None

    def get_action_execution_status(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get action execution status."""
        if obj.action_execution:
            return obj.action_execution.action_status
        return None

    def get_action_execution_status_display(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get action execution status display."""
        if obj.action_execution:
            return obj.action_execution.get_action_status_display()
        return None

    def get_step_name_en(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get step name in English."""
        if obj.target_step:
            return obj.target_step.step_name_en
        return None

    def get_step_name_ar(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get step name in Arabic."""
        if obj.target_step:
            return obj.target_step.step_name_ar
        return None

    def get_step_role_name_en(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get target step role name in English."""
        if obj.target_step and obj.target_step.role:
            return obj.target_step.role.name
        return None

    def get_step_role_name_ar(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get target step role name in Arabic."""
        if obj.target_step and obj.target_step.role:
            return obj.target_step.role.name_ar
        return None

    def get_next_step_name_en(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get next step name in English."""
        if obj.action_execution and obj.action_execution.next_step:
            return obj.action_execution.next_step.step_name_en
        return None

    def get_next_step_name_ar(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get next step name in Arabic."""
        if obj.action_execution and obj.action_execution.next_step:
            return obj.action_execution.next_step.step_name_ar
        return None

    def get_next_step_role_name_en(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get next step role name in English."""
        if obj.action_execution and obj.action_execution.next_step:
            role = obj.action_execution.next_step.role
            return role.name if role else None
        return None

    def get_next_step_role_name_ar(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> str | None:
        """Get next step role name in Arabic."""
        if obj.action_execution and obj.action_execution.next_step:
            role = obj.action_execution.next_step.role
            return role.name_ar if role else None
        return None

    def get_is_actor_submitter(
        self: "WorkflowAuditLogSerializer",
        obj: WorkflowAudit,
    ) -> bool:
        """Check if actor is the submitter."""
        workflow_instance = obj.workflow_instance
        if workflow_instance.submitted_by and obj.actor:
            return workflow_instance.submitted_by_id == obj.actor_id
        return False


class WorkflowStepDeadlineConfigSerializer(serializers.ModelSerializer):
    """Serializer for step deadline configuration."""

    workflow_name_en = serializers.CharField(source="workflow.name_en", read_only=True)
    workflow_name_ar = serializers.CharField(source="workflow.name_ar", read_only=True)
    step_name_en = serializers.CharField(source="step.name_en", read_only=True)
    step_name_ar = serializers.CharField(source="step.name_ar", read_only=True)

    class Meta:
        """Meta options."""

        model = WorkflowStepDeadlineConfig
        fields = [
            "id",
            "workflow",
            "workflow_name_en",
            "workflow_name_ar",
            "step",
            "step_name_en",
            "step_name_ar",
            "required_days",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(
        self: "WorkflowStepDeadlineConfigSerializer",
        attrs: dict,
    ) -> dict:
        """Ensure the step belongs to the workflow and is unique per workflow."""
        workflow = attrs.get("workflow") or getattr(self.instance, "workflow", None)
        step = attrs.get("step") or getattr(self.instance, "step", None)

        if workflow and step and step.workflow_id != workflow.id:
            raise serializers.ValidationError(
                {"step": _("The step must belong to the selected workflow.")},
            )

        # Enforce at most one config per (workflow, step) at the API level
        if workflow and step:
            qs = WorkflowStepDeadlineConfig.objects.filter(workflow=workflow, step=step)
            if self.instance is not None:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {
                        "step": _(
                            "A deadline configuration already exists for this workflow step.",
                        ),
                    },
                    code="invalid",
                )
        return attrs


class ReopenTargetStepSerializer(serializers.ModelSerializer):
    """Read-only serializer for eligible reopen target steps."""

    class Meta:
        """Meta options."""

        model = StepExecution
        fields = [
            "id",
            "step_name_en",
            "step_name_ar",
            "step_order",
            "is_initial",
            "status",
        ]
        read_only_fields = fields


class WorkflowReopenSerializer(serializers.Serializer):
    """Input serializer for the reopen-for-correction endpoint."""

    target_step_execution_id = serializers.CharField(
        help_text=_("StepExecution ID to reopen the workflow to."),
    )
    notes = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
        help_text=_("Correction note visible on the frontend."),
    )
