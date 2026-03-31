"""Workflow models."""

from datetime import timedelta
from typing import Any

from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils.translation import gettext_lazy as _

from core.models import BaseModel
from identity.models import Role, User


class Workflow(BaseModel):
    """Workflow model."""

    name_ar = models.CharField(max_length=255, blank=True, null=True)
    name_en = models.CharField(max_length=255, blank=True, null=True)
    active = models.BooleanField(default=True)
    version = models.IntegerField(
        default=1,
        help_text=_(
            "Workflow version. Increment when workflow structure changes "
            "(steps added/removed/reordered). New submissions use the latest "
            "version; existing instances stay locked to their submission version.",
        ),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self: "Workflow") -> str:
        """Return string representation."""
        return self.name_en


class Step(BaseModel):
    """Step model."""

    workflow = models.ForeignKey(
        Workflow,
        related_name="steps",
        on_delete=models.CASCADE,
    )
    name_ar = models.CharField(max_length=255)
    name_en = models.CharField(max_length=255)
    is_initial = models.BooleanField(
        default=False,
        help_text=_(
            "Whether this is the initial step of the workflow (only one per workflow)",
        ),
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        related_name="steps",
    )
    x_position = models.FloatField(blank=True, null=True)
    y_position = models.FloatField(blank=True, null=True)

    def __str__(self: "Step") -> str:
        """Return string representation."""
        initial_marker = " (Initial)" if self.is_initial else ""
        return f"{self.name_en}{initial_marker}"

    class Meta:
        """Meta options."""

        ordering = ["is_initial", "id"]  # Initial step first, then by ID


class ActionTypeChoices(models.TextChoices):
    """Action type choices."""

    COMPLETE_APPLICATION = "complete_application", _("Complete Application")
    STEP = "step", _("Step")
    RETURN_TO_SUBMITTER = "return_to_submitter", _("Return to Submitter")


class ActionStatusChoices(models.TextChoices):
    """Action status choices."""

    APPROVED = "approved", _("Approved")
    CANCELLED = "cancelled", _("Cancelled")
    REJECTED = "rejected", _("Rejected")


class Action(BaseModel):
    """Action model."""

    name_en = models.CharField(max_length=255)
    name_ar = models.CharField(max_length=255)
    action_type = models.CharField(
        max_length=20,
        choices=ActionTypeChoices.choices,
        default=ActionTypeChoices.STEP,
    )
    status = models.CharField(
        max_length=20,
        choices=ActionStatusChoices.choices,
        default=ActionStatusChoices.APPROVED,
    )
    step = models.ForeignKey(
        Step,
        on_delete=models.CASCADE,
        related_name="actions_from",
    )
    next_step = models.ForeignKey(
        Step,
        on_delete=models.CASCADE,
        related_name="actions_to",
        blank=True,
        null=True,
    )

    def clean(self: "Action") -> None:
        """Validate that next_step is not the same as step and link_form logic."""
        from django.core.exceptions import ValidationError

        # Check for circular reference
        if self.next_step and self.step and self.next_step == self.step:
            raise ValidationError(
                {
                    "next_step": _(
                        "Next step cannot be the same as the current step. This would "
                        "create a circular reference.",
                    ),
                },
            )

    def save(self: "Action", *args: Any, **kwargs: Any) -> None:
        """Override save to run validation."""
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self: "Action") -> str:
        """Return string representation."""
        return self.name_en


# ===== NEW WORKFLOW EXECUTION MODELS =====


class WorkflowExecutionStatusChoices(models.TextChoices):
    """Workflow execution status choices."""

    DRAFT = "draft", _("Draft")
    SUBMITTED = "submitted", _("Submitted")
    ACTIVE = "active", _("Active")
    PAUSED = "paused", _("Paused")
    COMPLETED = "completed", _("Completed")
    CANCELLED = "cancelled", _("Cancelled")
    REJECTED = "rejected", _("Rejected")
    FAILED = "failed", _("Failed")
    ARCHIVED = "archived", _("Archived")


class WorkflowInstance(BaseModel):
    """Track content progress through a workflow."""

    # Content link (GenericForeignKey)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.CharField(max_length=26)
    content_object = GenericForeignKey("content_type", "object_id")

    # Core fields
    workflow = models.ForeignKey(
        Workflow,
        on_delete=models.PROTECT,
        related_name="instances",
    )
    workflow_version = models.IntegerField(
        default=1,
        help_text=_("Workflow version at submission time (locked)."),
    )
    current_step = models.ForeignKey(
        "StepExecution",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="active_instances",
        help_text=_("Current step execution (frozen snapshot for versioning)"),
    )

    # Status and tracking
    status = models.CharField(
        max_length=20,
        choices=WorkflowExecutionStatusChoices.choices,
        default=WorkflowExecutionStatusChoices.DRAFT,
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    last_activity = models.DateTimeField(auto_now=True)

    # Submitter fields (employee or citizen)
    submitted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="submitted_workflow_instances",
        help_text=_(
            "User who submitted this workflow. Set to NULL if user account is deleted.",
        ),
    )
    submitted_at = models.DateTimeField(null=True, blank=True)

    # Assignment fields
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        related_name="assigned_workflow_instances",
    )
    assigned_at = models.DateTimeField(null=True, blank=True)
    assignment_status = models.CharField(
        max_length=20,
        choices=[
            ("unassigned", _("Unassigned")),
            ("assigned", _("Assigned")),
            ("completed", _("Completed")),
        ],
        default="unassigned",
    )

    # Metadata
    metadata = models.JSONField(
        default=dict,
        blank=True,
    )  # Store application-specific data
    priority = models.IntegerField(default=1)  # 1=Low, 2=Normal, 3=High, 4=Urgent

    class Meta:
        """Meta options."""

        db_table = "workflow_instances"
        ordering = ["-last_activity"]
        unique_together = ["content_type", "object_id"]
        indexes = [
            models.Index(fields=["status", "current_step"]),
            models.Index(fields=["workflow", "status"]),
            models.Index(fields=["content_type", "object_id"]),
        ]

    def __str__(self: "WorkflowInstance") -> str:
        """Return string representation."""
        content_name = str(self.content_object) if self.content_object else "Unknown"
        return f"Workflow {self.workflow.name_en} - {content_name}"

    @property
    def is_active(self: "WorkflowInstance") -> bool:
        """Check if workflow instance is active."""
        return self.status in ["submitted", "active", "paused"]

    @property
    def is_completed(self: "WorkflowInstance") -> bool:
        """Check if workflow instance is completed."""
        return self.status in ["completed", "cancelled", "archived"]

    @property
    def is_published(self: "WorkflowInstance") -> bool:
        """Check if workflow instance is published."""
        return self.status == "completed"

    def get_next_available_steps(self: "WorkflowInstance") -> list["StepExecution"]:
        """Get all possible next step executions based on current step and actions.

        Returns frozen StepExecution snapshots for versioning consistency.
        """
        if not self.current_step:
            # If no current step, return initial step execution
            return list(
                StepExecution.objects.filter(
                    workflow_instance=self,
                    is_initial=True,
                )[:1],
            )

        # Get action executions (frozen snapshots) that can lead to next steps
        action_executions = ActionExecution.objects.filter(
            workflow_instance=self,
            step_execution=self.current_step,
            action_type="step",
        ).select_related("next_step_execution")

        # Return the frozen StepExecution objects
        return [
            action_exec.next_step_execution
            for action_exec in action_executions
            if action_exec.next_step_execution
        ]

    def get_initial_step(self: "WorkflowInstance") -> Step:
        """Get the initial step of the workflow."""
        return self.workflow.steps.filter(is_initial=True).first()

    def reset_assignment(self: "WorkflowInstance") -> None:
        """Reset assignment fields when moving to next step."""
        self.assigned_to = None
        self.assigned_at = None
        self.assignment_status = "unassigned"
        self.save()


class StepExecutionStatusChoices(models.TextChoices):
    """Step execution status choices."""

    PENDING = "pending", _("Pending")
    IN_PROGRESS = "in_progress", _("In Progress")
    COMPLETED = "completed", _("Completed")
    FAILED = "failed", _("Failed")
    SKIPPED = "skipped", _("Skipped")


class StepExecution(BaseModel):
    """Track execution of individual steps within a workflow instance.

    Stores frozen step snapshots at submission time for version locking.
    """

    # Core fields
    workflow_instance = models.ForeignKey(
        WorkflowInstance,
        on_delete=models.CASCADE,
        related_name="step_executions",
    )
    step = models.ForeignKey(
        Step,
        on_delete=models.PROTECT,
        related_name="executions",
        null=True,
        blank=True,
        help_text=_("Step reference (null for submitter steps)"),
    )

    # Frozen snapshot of step at submission time
    step_name_ar = models.CharField(max_length=255, blank=True)
    step_name_en = models.CharField(max_length=255, blank=True)
    role = models.ForeignKey(
        Role,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        related_name="step_executions",
    )
    is_initial = models.BooleanField(default=False)
    is_submitter_step = models.BooleanField(
        default=False,
        help_text=_(
            "Whether this is a special step for the submitter (returned items)",
        ),
    )
    step_order = models.IntegerField(
        default=0,
        help_text=_("Order of step in workflow at submission time"),
    )

    # Status and timing
    status = models.CharField(
        max_length=20,
        choices=StepExecutionStatusChoices.choices,
        default="pending",
    )
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    # Execution details
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.PROTECT,
        blank=True,
        null=True,
        related_name="step_executions",
    )
    notes = models.TextField(blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        """Meta options."""

        db_table = "step_executions"
        ordering = ["step_order", "started_at"]
        # Note: unique_together doesn't work well with nullable step for submitter steps
        # We'll handle uniqueness in application logic (only one submitter step per instance)
        indexes = [
            models.Index(fields=["status", "assigned_to"]),
            models.Index(fields=["workflow_instance", "status"]),
            models.Index(fields=["workflow_instance", "is_submitter_step"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["workflow_instance", "step"],
                condition=models.Q(step__isnull=False),
                name="unique_step_per_instance",
            ),
            models.UniqueConstraint(
                fields=["workflow_instance"],
                condition=models.Q(is_submitter_step=True),
                name="unique_submitter_step_per_instance",
            ),
        ]

    def get_next_step_execution(self: "StepExecution") -> "StepExecution | None":
        """Get the next step execution in order."""
        return StepExecution.objects.filter(
            workflow_instance=self.workflow_instance,
            step_order=self.step_order + 1,
        ).first()

    def __str__(self: "StepExecution") -> str:
        """Return string representation."""
        content_name = (
            str(self.workflow_instance.content_object)
            if self.workflow_instance.content_object
            else "Unknown"
        )
        return f"{content_name} - {self.step_name_en or self.step.name_en}"

    @property
    def duration(self: "StepExecution") -> timedelta | None:
        """Calculate execution duration."""
        if self.started_at and self.completed_at:
            return self.completed_at - self.started_at  # type: ignore
        return None


class ActionExecution(BaseModel):
    """Frozen snapshot of actions available at submission time.

    Stores action snapshots for version locking, ensuring actions remain
    available even if the workflow definition changes.
    """

    # Core fields
    workflow = models.ForeignKey(
        WorkflowInstance,
        on_delete=models.CASCADE,
        related_name="action_executions",
    )
    step = models.ForeignKey(
        StepExecution,
        on_delete=models.CASCADE,
        related_name="action_executions",
        help_text=_("Step execution this action belongs to"),
    )
    action = models.ForeignKey(
        Action,
        on_delete=models.PROTECT,
        related_name="executions",
        null=True,
        blank=True,
        help_text=_("Original action reference (for audit)"),
    )

    # Frozen snapshot of action at submission time
    action_name_en = models.CharField(
        max_length=255,
        help_text=_("Action name in English (frozen)"),
    )
    action_name_ar = models.CharField(
        max_length=255,
        help_text=_("Action name in Arabic (frozen)"),
    )
    action_type = models.CharField(
        max_length=20,
        choices=ActionTypeChoices.choices,
        help_text=_("Action type (frozen)"),
    )
    action_status = models.CharField(
        max_length=20,
        choices=ActionStatusChoices.choices,
        help_text=_("Action status (frozen)"),
    )

    # Frozen reference to next step execution (not live Step)
    next_step = models.ForeignKey(
        StepExecution,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="actions_leading_to",
        help_text=_("Next step execution (frozen reference)"),
    )

    class Meta:
        """Meta options."""

        db_table = "action_executions"
        ordering = ["created_at"]
        unique_together = ["workflow", "step", "action"]
        indexes = [
            models.Index(fields=["step", "action_type"]),
            models.Index(fields=["workflow", "step"]),
        ]

    def __str__(self: "ActionExecution") -> str:
        """Return string representation."""
        return f"{self.action_name_en} ({self.get_action_type_display()})"


class ActionAuditTypeChoices(models.TextChoices):
    """Action audit type choices."""

    WORKFLOW_STARTED = "workflow_started", _("Workflow Started")
    STEP_STARTED = "step_started", _("Step Started")
    STEP_COMPLETED = "step_completed", _("Step Completed")
    STEP_FAILED = "step_failed", _("Step Failed")
    TRANSITION_EXECUTED = "transition_executed", _("Transition Executed")
    FORM_SUBMITTED = "form_submitted", _("Form Submitted")
    STATUS_CHANGED = "status_changed", _("Status Changed")
    ASSIGNED = "assigned", _("Assigned")
    RELEASED = "released", _("Released")
    NOTE_ADDED = "note_added", _("Note Added")
    RETURN_TO_SUBMITTER = "return_to_submitter", _("Return to Submitter")
    WORKFLOW_REOPENED = "workflow_reopened", _("Workflow Reopened")


class WorkflowAudit(BaseModel):
    """Complete audit trail of all workflow actions and state changes."""

    # Core fields
    workflow_instance = models.ForeignKey(
        WorkflowInstance,
        on_delete=models.CASCADE,
        related_name="audit_logs",
    )
    action_type = models.CharField(
        max_length=50,
        choices=ActionAuditTypeChoices.choices,
    )

    # Actor and target
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workflow_audit_actions",
        help_text=_("User who performed this action"),
    )
    target_step = models.ForeignKey(
        StepExecution,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    action_execution = models.ForeignKey(
        "ActionExecution",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
        help_text=_("The action execution (frozen snapshot) that was taken"),
    )

    # Data and context
    data_before = models.JSONField(default=dict, blank=True)  # State before action
    data_after = models.JSONField(default=dict, blank=True)  # State after action
    additional_data = models.JSONField(default=dict, blank=True)  # Extra context
    notes = models.TextField(
        blank=True,
        help_text=_("Notes added by reviewer when taking this action"),
    )

    # Metadata
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)

    class Meta:
        """Meta options."""

        db_table = "workflow_audit"
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["workflow_instance", "action_type"]),
            models.Index(fields=["actor", "timestamp"]),
            models.Index(fields=["action_type", "timestamp"]),
            models.Index(fields=["workflow_instance", "notes"]),
            models.Index(fields=["action_execution", "timestamp"]),
        ]

    def __str__(self: "WorkflowAudit") -> str:
        """Return string representation."""
        content_name = (
            str(self.workflow_instance.content_object)
            if self.workflow_instance.content_object
            else "Unknown"
        )
        actor_info = (
            f" by {self.actor.full_name}" if self.actor and self.actor.full_name else ""
        )
        return (
            f"{content_name} - {self.get_action_type_display()}{actor_info} "
            f"at {self.timestamp}"
        )


class ContentTypeChoices(models.TextChoices):
    """Content type choices."""

    KPI = "kpi", _("KPI")
    KPI_WITH_TRENDS = "kpiwithtrends", _("KPI With Trends")
    DATASET = "dataset", _("Dataset")
    DASHBOARD = "dashboard", _("Dashboard")
    TOPIC = "topic", _("Topic")
    SECTION = "section", _("Section")
    FOLDER = "folder", _("Folder")
    RESEARCHER_APPLICATION = "researcher_application", _("Researcher Application")
    REQUEST_DATA_APPLICATION = "request_data_application", _("Request Data Application")
    EXTERNAL_ENTITY_EXCEL_APPLICATION = (
        "external_entity_excel_application",
        _("External Entity Excel Application"),
    )


class ContentWorkflowMapping(BaseModel):
    """Maps content types to their default workflows.

    This lookup table allows admins to configure which workflow
    is used for each content type or service without code changes.

    Example:
    - KPI → "Content Publishing Workflow"
    - Dataset → "Dataset Publishing Workflow"
    - Topic → "Content Publishing Workflow"
    """

    content_type = models.CharField(
        max_length=50,
        choices=ContentTypeChoices.choices,
        unique=True,
        help_text=_("Content type identifier (kpi, dataset, topic, etc.)"),
    )
    workflow = models.ForeignKey(
        Workflow,
        on_delete=models.PROTECT,
        related_name="content_mappings",
        help_text=_("Default workflow for this content type"),
        blank=True,
        null=True,
    )

    class Meta:
        """Meta options."""

        db_table = "content_workflow_mappings"
        verbose_name = _("Content Workflow Mapping")
        verbose_name_plural = _("Content Workflow Mappings")
        indexes = [
            models.Index(fields=["content_type"]),
        ]

    def __str__(self: "ContentWorkflowMapping") -> str:
        """Return string representation."""
        workflow_name = self.workflow.name_en if self.workflow else "No workflow"
        return f"{self.get_content_type_display()} → {workflow_name}"


class WorkflowStepDeadlineConfig(BaseModel):
    """Per-step deadline configuration (business days)."""

    workflow = models.ForeignKey(
        Workflow,
        on_delete=models.CASCADE,
        related_name="step_deadline_configs",
    )
    step = models.ForeignKey(
        Step,
        on_delete=models.CASCADE,
        related_name="deadline_configs",
    )
    required_days = models.PositiveIntegerField(
        help_text=_(
            "Number of business days allowed for this step (excludes Fri/Sat).",
        ),
    )

    class Meta:
        """Meta options."""

        db_table = "workflow_step_deadline_config"
        verbose_name = _("Step Deadline Configuration")
        verbose_name_plural = _("Step Deadline Configurations")
        constraints = [
            models.UniqueConstraint(
                fields=["workflow", "step"],
                name="unique_deadline_config_per_step",
            ),
        ]

    def __str__(self: "WorkflowStepDeadlineConfig") -> str:
        """Return string representation."""
        return f"{self.step} – {self.required_days} business days"


class StepEscalationEvent(BaseModel):
    """Immutable snapshot of an escalation event for dashboard analytics."""

    step_execution = models.OneToOneField(
        StepExecution,
        on_delete=models.CASCADE,
        related_name="escalation_event",
    )
    workflow_instance = models.ForeignKey(
        WorkflowInstance,
        on_delete=models.CASCADE,
        related_name="escalation_events",
    )
    workflow = models.ForeignKey(
        Workflow,
        on_delete=models.CASCADE,
        related_name="escalation_events",
    )
    step = models.ForeignKey(
        Step,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="escalation_events",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="escalation_events",
    )
    role_name = models.CharField(
        max_length=255,
        help_text=_("Snapshot of role name at escalation time."),
        null=True,
        blank=True,
    )
    step_started_at = models.DateTimeField(
        help_text=_("When the step execution started (snapshot)."),
    )
    required_days = models.PositiveIntegerField(
        help_text=_("Configured deadline in business days (snapshot)."),
    )
    elapsed_business_days = models.PositiveIntegerField(
        help_text=_("Business days elapsed at escalation time."),
    )
    overdue_by_days = models.PositiveIntegerField(
        help_text=_("Business days overdue at escalation time."),
    )
    escalated_at = models.DateTimeField(
        help_text=_("Timestamp when the escalation was triggered."),
    )

    class Meta:
        """Meta options."""

        db_table = "step_escalation_events"
        verbose_name = _("Step Escalation Event")
        verbose_name_plural = _("Step Escalation Events")
        ordering = ["-escalated_at"]
        indexes = [
            models.Index(fields=["workflow", "escalated_at"]),
            models.Index(fields=["workflow_instance", "escalated_at"]),
            models.Index(fields=["step", "escalated_at"]),
        ]

    def __str__(self: "StepEscalationEvent") -> str:
        """Return string representation."""
        return (
            f"Escalation for {self.workflow_instance_id} at step "
            f"{self.step_id} – overdue by {self.overdue_by_days}d"
        )


class StepEscalationRecipient(BaseModel):
    """Snapshot of an employee who was notified during an escalation."""

    event = models.ForeignKey(
        StepEscalationEvent,
        on_delete=models.CASCADE,
        related_name="recipients",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="escalation_recipients",
    )
    user_email = models.CharField(
        max_length=255,
        help_text=_("Snapshot of recipient email at escalation time."),
    )
    user_full_name = models.CharField(
        max_length=255,
        help_text=_("Snapshot of recipient full name at escalation time."),
    )

    class Meta:
        """Meta options."""

        db_table = "step_escalation_recipients"
        verbose_name = _("Step Escalation Recipient")
        verbose_name_plural = _("Step Escalation Recipients")
        constraints = [
            models.UniqueConstraint(
                fields=["event", "user"],
                name="unique_recipient_per_event",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "event"]),
        ]

    def __str__(self: "StepEscalationRecipient") -> str:
        """Return string representation."""
        return f"{self.user_full_name} ({self.user_email}) – event {self.event_id}"
