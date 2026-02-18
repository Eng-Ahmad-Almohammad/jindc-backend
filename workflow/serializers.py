"""Serializers for workflow app."""

from typing import Any

from django.utils.translation import gettext_lazy as _
from rest_framework import serializers

from workflow.models import (
    Action,
    ActionExecution,
    ContentWorkflowMapping,
    Step,
    Workflow,
    WorkflowAudit,
    WorkflowInstance,
)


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
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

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

    content_type_display = serializers.CharField(
        source="content_type.model",
        read_only=True,
    )
    content_name_en = serializers.SerializerMethodField()
    content_name_ar = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = WorkflowInstance
        fields = [
            "id",
            "content_type",
            "content_type_display",
            "object_id",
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
    content_type_display = serializers.CharField(
        source="content_type.model",
        read_only=True,
    )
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
        return ActionExecutionSerializer(action_executions, many=True).data


class WorkflowActionSerializer(serializers.Serializer):
    """Serializer for workflow action requests.

    Note: action_id refers to ActionExecution ID (frozen snapshot),
    not the live Action ID.
    """

    action_id = serializers.CharField(
        help_text="ActionExecution ID (frozen snapshot of the action)",
    )
    notes = serializers.CharField(required=False, allow_blank=True)
