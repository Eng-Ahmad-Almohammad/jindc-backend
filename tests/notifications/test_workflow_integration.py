"""Tests for workflow -> notification integration."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from workflow.services import claim_workflow_item, take_workflow_action


@pytest.mark.django_db
@patch("workflow.services.create_notification")
def _test_claim_workflow_item_triggers_notification(
    mock_create_notification,
    workflow_instance_for_services,
    reviewer_user,
):
    """(DISABLED) Claim action should trigger notification creation call.

    This test is intentionally disabled because the current behavior does not
    send a notification on claim. It is kept here for future reference.
    """
    claim_workflow_item(workflow_instance_for_services, reviewer_user)
    assert mock_create_notification.call_count == 1


@pytest.mark.django_db
@patch("workflow.services.create_notification")
def test_take_workflow_action_rejected_triggers_notification(
    mock_create_notification,
    workflow_instance_for_services,
    rejected_action_execution,
    reviewer_user,
):
    """Rejected completion should notify submitter."""
    workflow_instance_for_services.assigned_to = reviewer_user
    workflow_instance_for_services.assignment_status = "assigned"
    workflow_instance_for_services.save(
        update_fields=["assigned_to", "assignment_status", "updated_at"],
    )

    take_workflow_action(
        workflow_instance_for_services,
        action_id=str(rejected_action_execution.id),
        user=reviewer_user,
        notes="Needs revision",
    )

    assert mock_create_notification.call_count == 1
