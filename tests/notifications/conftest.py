"""Fixtures for notifications tests."""

from __future__ import annotations

import pytest
from django.contrib.contenttypes.models import ContentType
from rest_framework.test import APIClient

from identity.models import Role, User, UserRole
from notifications.models import Notification, NotificationType
from workflow.models import (
    Action,
    ActionExecution,
    ActionStatusChoices,
    ActionTypeChoices,
    Step,
    StepExecution,
    StepExecutionStatusChoices,
    Workflow,
    WorkflowExecutionStatusChoices,
    WorkflowInstance,
)


@pytest.fixture
def user() -> User:
    """Create a regular user."""
    return User.objects.create_user(
        email="notif-user@example.com",
        password="testpass123",
        full_name="Notification User",
    )


@pytest.fixture
def submitter_user() -> User:
    """Create a submitter user."""
    return User.objects.create_user(
        email="submitter@example.com",
        password="testpass123",
        full_name="Submitter User",
    )


@pytest.fixture
def reviewer_user() -> User:
    """Create a reviewer user."""
    return User.objects.create_user(
        email="reviewer@example.com",
        password="testpass123",
        full_name="Reviewer User",
    )


@pytest.fixture
def authenticated_api_client(api_client: APIClient, user: User) -> APIClient:
    """Return authenticated API client."""
    api_client.force_authenticate(user=user)
    return api_client


@pytest.fixture
def sample_notification(user: User) -> Notification:
    """Create a sample notification."""
    return Notification.objects.create(
        user=user,
        notification_type=NotificationType.WORKFLOW_ASSIGNED,
        title_en="Assigned",
        title_ar="تم الإسناد",
        message_en="You were assigned",
        message_ar="تم إسنادك",
        channels=["in_app", "email"],
    )


@pytest.fixture
def workflow_role() -> Role:
    """Create a role for workflow steps."""
    return Role.objects.create(
        name="Workflow Reviewer",
        name_ar="مراجع سير العمل",
        description="Can review",
    )


@pytest.fixture
def workflow_instance_for_services(
    submitter_user: User,
    reviewer_user: User,
    workflow_role: Role,
) -> WorkflowInstance:
    """Create a minimal workflow instance suitable for service tests."""
    UserRole.objects.create(user=reviewer_user, role=workflow_role)

    workflow = Workflow.objects.create(
        name_en="Content Workflow",
        name_ar="سير عمل المحتوى",
        active=True,
    )
    step = Step.objects.create(
        workflow=workflow,
        name_en="Review",
        name_ar="مراجعة",
        is_initial=True,
        role=workflow_role,
    )

    content_type = ContentType.objects.get_for_model(User)
    workflow_instance = WorkflowInstance.objects.create(
        content_type=content_type,
        object_id=str(submitter_user.id),
        workflow=workflow,
        workflow_version=1,
        status=WorkflowExecutionStatusChoices.SUBMITTED,
        submitted_by=submitter_user,
    )
    step_execution = StepExecution.objects.create(
        workflow_instance=workflow_instance,
        step=step,
        step_name_en=step.name_en,
        step_name_ar=step.name_ar,
        role=workflow_role,
        is_initial=True,
        step_order=1,
        status=StepExecutionStatusChoices.IN_PROGRESS,
    )
    workflow_instance.current_step = step_execution
    workflow_instance.save(update_fields=["current_step", "updated_at"])
    return workflow_instance


@pytest.fixture
def rejected_action_execution(
    workflow_instance_for_services: WorkflowInstance,
) -> ActionExecution:
    """Create a rejected complete-application action execution."""
    step_execution = workflow_instance_for_services.current_step
    assert step_execution is not None
    action = Action.objects.create(
        step=step_execution.step,
        name_en="Reject",
        name_ar="رفض",
        action_type=ActionTypeChoices.COMPLETE_APPLICATION,
        status=ActionStatusChoices.REJECTED,
    )
    return ActionExecution.objects.create(
        workflow=workflow_instance_for_services,
        step=step_execution,
        action=action,
        action_name_en=action.name_en,
        action_name_ar=action.name_ar,
        action_type=ActionTypeChoices.COMPLETE_APPLICATION,
        action_status=ActionStatusChoices.REJECTED,
    )
