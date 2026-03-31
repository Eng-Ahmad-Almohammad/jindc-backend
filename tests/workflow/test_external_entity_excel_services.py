"""Tests for external-entity Excel workflow service hooks."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from django.contrib.contenttypes.models import ContentType

from applications.models import Directorate, ExternalEntityExcelApplication
from identity.models import Role, User
from workflow.models import (
    Step,
    StepExecution,
    StepExecutionStatusChoices,
    Workflow,
    WorkflowExecutionStatusChoices,
    WorkflowInstance,
)
from workflow.services import _apply_external_entity_excel_payload, _on_external_entity_excel_approved


@pytest.fixture()
def employee(db) -> User:
    return User.objects.create_user(
        email="emp@example.com",
        password="x",
        full_name="Employee",
        is_active=True,
    )


@pytest.fixture()
def liaison_role(db) -> Role:
    return Role.objects.create(
        name="Liaison Officer - Test Org",
        name_ar="جهة تجريبية",
        is_protected=True,
        is_liaison_officer=True,
        is_active=True,
    )


@pytest.fixture()
def directorate(db) -> Directorate:
    return Directorate.objects.create(
        name_en="Dir",
        name_ar="مديرية",
        is_active=True,
    )


@pytest.mark.django_db
def test_apply_external_entity_payload_requires_filled_files(
    employee,
    liaison_role,
    directorate,
) -> None:
    """Liaison → data auditor transition requires filled_excel_files."""
    app = ExternalEntityExcelApplication.objects.create(
        user=employee,
        note="n",
        directorate=directorate,
        liaison_officer_role=liaison_role,
    )
    wf = Workflow.objects.create(name_en="W", name_ar="س")
    ct = ContentType.objects.get_for_model(ExternalEntityExcelApplication)
    wi = WorkflowInstance.objects.create(
        content_type=ct,
        object_id=str(app.id),
        workflow=wf,
        workflow_version=1,
        status=WorkflowExecutionStatusChoices.ACTIVE,
        submitted_by=employee,
    )
    step_liaison = Step.objects.create(
        workflow=wf,
        name_en="External Entity Excel Liaison Officer Review",
        name_ar="ضابط",
        is_initial=False,
        role=liaison_role,
    )
    step_auditor = Step.objects.create(
        workflow=wf,
        name_en="External Entity Excel Data Auditor Review",
        name_ar="مدقق",
        is_initial=False,
        role=liaison_role,
    )
    se_l = StepExecution.objects.create(
        workflow_instance=wi,
        step=step_liaison,
        step_name_en=step_liaison.name_en,
        step_name_ar=step_liaison.name_ar,
        role=liaison_role,
        is_initial=False,
        step_order=2,
        status=StepExecutionStatusChoices.IN_PROGRESS,
    )
    se_a = StepExecution.objects.create(
        workflow_instance=wi,
        step=step_auditor,
        step_name_en=step_auditor.name_en,
        step_name_ar=step_auditor.name_ar,
        role=liaison_role,
        is_initial=False,
        step_order=3,
        status=StepExecutionStatusChoices.PENDING,
    )
    from rest_framework.exceptions import ValidationError

    with pytest.raises(ValidationError, match="filled"):
        _apply_external_entity_excel_payload(wi, se_l, se_a, {})


@pytest.mark.django_db
def test_on_external_entity_excel_approved_prints(
    employee,
    liaison_role,
    directorate,
) -> None:
    """Approval hook prints a marker line (stub)."""
    app = ExternalEntityExcelApplication.objects.create(
        user=employee,
        note="n",
        directorate=directorate,
        liaison_officer_role=liaison_role,
    )
    with patch("builtins.print") as p:
        _on_external_entity_excel_approved(app)
    p.assert_called_once()
    call_args = p.call_args[0]
    assert call_args[0] == "EXTERNAL_ENTITY_EXCEL_APPROVED"
    assert str(app.id) in call_args or app.id in call_args
    assert app.application_number in call_args
