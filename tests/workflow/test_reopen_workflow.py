"""Tests for application workflow reopen-for-correction feature."""

from __future__ import annotations

import pytest
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIRequestFactory, force_authenticate

from applications.models import Directorate, RequestDataApplication, RequestDataApplicationOutput, ResearcherApplication
from audit.models import AuditLog
from cms.service_instructions.models import ServiceChoices, ServiceInstruction
from identity.models import (
    Permission,
    PublicCapabilitiesChoices,
    PublicCapability,
    Role,
    RolePermission,
    User,
    UserRole,
)
from workflow.models import (
    ActionAuditTypeChoices,
    StepExecution,
    StepExecutionStatusChoices,
    WorkflowAudit,
    WorkflowExecutionStatusChoices,
    WorkflowInstance,
)
from workflow.services import get_reopen_target_steps, get_review_pool, reopen_application_workflow
from workflow.views import WorkflowReopenTargetsView, WorkflowReopenView

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def reviewer_role(db) -> Role:
    """A role representing a generic reviewer."""
    return Role.objects.create(
        name="Reviewer",
        name_ar="المراجع",
        is_active=True,
    )


@pytest.fixture()
def reopen_permission(db) -> Permission:
    """The reopen permission."""
    perm, _ = Permission.objects.get_or_create(
        code="workflow.workflowinstance.reopen_workflowinstance",
        defaults={
            "description_en": "Reopen workflow instance",
            "description_ar": "إعادة فتح سير عمل",
        },
    )
    return perm


@pytest.fixture()
def admin_user(db, reviewer_role, reopen_permission) -> User:
    """Employee user with reopen permission and reviewer role."""
    user = User.objects.create_user(
        email="reopen_admin@test.com",
        password="testpass123",
        full_name="Reopen Admin",
        is_active=True,
        is_verified=True,
    )
    role = Role.objects.create(
        name="Reopen Admin Role",
        name_ar="دور مسؤول إعادة الفتح",
        is_active=True,
    )
    RolePermission.objects.create(role=role, permission=reopen_permission)
    UserRole.objects.create(user=user, role=role)
    UserRole.objects.create(user=user, role=reviewer_role)
    return user


@pytest.fixture()
def unprivileged_user(db) -> User:
    """Employee user without reopen permission."""
    return User.objects.create_user(
        email="no_reopen@test.com",
        password="testpass123",
        full_name="No Reopen",
        is_active=True,
        is_verified=True,
    )


@pytest.fixture()
def applicant_user(db) -> User:
    """Citizen who submits applications."""
    return User.objects.create_user(
        email="citizen@test.com",
        password="testpass123",
        full_name="Citizen",
        is_active=True,
        is_verified=True,
    )


@pytest.fixture()
def service_instruction_researcher(db) -> ServiceInstruction:
    """ServiceInstruction for researcher."""
    si, _ = ServiceInstruction.objects.get_or_create(
        service=ServiceChoices.TRANSFER_TO_RESEARCHER,
        defaults={"text_ar": "تعليمات", "text_en": "Instructions"},
    )
    return si


@pytest.fixture()
def researcher_app(
    db,
    applicant_user,
    service_instruction_researcher,
) -> ResearcherApplication:
    """A researcher application instance."""
    return ResearcherApplication.objects.create(
        user=applicant_user,
        reason="Research purposes",
        terms_accepted=True,
        proof_document="test.pdf",
        service_instruction=service_instruction_researcher,
    )


@pytest.fixture()
def directorate(db) -> Directorate:
    """A directorate for request-data app."""
    return Directorate.objects.create(
        name_ar="المديرية",
        name_en="Test Directorate",
        is_active=True,
    )


@pytest.fixture()
def service_instruction_request_data(db) -> ServiceInstruction:
    """ServiceInstruction for request-data."""
    si, _ = ServiceInstruction.objects.get_or_create(
        service=ServiceChoices.STATISTICAL_DATA_REQUEST,
        defaults={"text_ar": "تعليمات البيانات", "text_en": "Data Instructions"},
    )
    return si


@pytest.fixture()
def request_data_app(
    db,
    applicant_user,
    directorate,
    service_instruction_request_data,
) -> RequestDataApplication:
    """A request-data application instance."""
    return RequestDataApplication.objects.create(
        user=applicant_user,
        details="Need data for research.",
        reason="studies_and_research",
        directorate=directorate,
        terms_accepted=True,
        service_instruction=service_instruction_request_data,
    )


def _build_workflow_instance(
    content_object,
    submitted_by,
    reviewer_role,
    *,
    instance_status=WorkflowExecutionStatusChoices.COMPLETED,
    num_steps: int = 3,
):
    """Build a workflow instance with step executions for an application.

    Returns (WorkflowInstance, list[StepExecution]).
    """
    from workflow.models import Workflow

    ct = ContentType.objects.get_for_model(content_object)
    workflow = Workflow.objects.create(
        name_en="Test Workflow", name_ar="سير عمل تجريبي"
    )

    wi = WorkflowInstance.objects.create(
        content_type=ct,
        object_id=str(content_object.id),
        workflow=workflow,
        workflow_version=1,
        status=instance_status,
        submitted_by=submitted_by,
        submitted_at=timezone.now(),
        completed_at=(
            timezone.now()
            if instance_status
            in (
                WorkflowExecutionStatusChoices.COMPLETED,
                WorkflowExecutionStatusChoices.REJECTED,
            )
            else None
        ),
        published_at=(
            timezone.now()
            if instance_status == WorkflowExecutionStatusChoices.COMPLETED
            else None
        ),
    )

    steps = []
    for i in range(1, num_steps + 1):
        se = StepExecution.objects.create(
            workflow_instance=wi,
            step_name_en=f"Step {i}",
            step_name_ar=f"خطوة {i}",
            role=reviewer_role,
            is_initial=(i == 1),
            step_order=i,
            status=StepExecutionStatusChoices.COMPLETED,
            started_at=timezone.now(),
            completed_at=timezone.now(),
        )
        steps.append(se)

    wi.current_step = steps[-1]
    wi.save(update_fields=["current_step"])
    return wi, steps


# ---------------------------------------------------------------------------
# Service layer tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestReopenApplicationWorkflowService:
    """Tests for reopen_application_workflow service function."""

    def test_reopen_completed_researcher_to_step1(
        self,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        """Reopen from COMPLETED resets target + downstream, undoes capability."""
        PublicCapability.objects.create(
            user=applicant_user,
            capability_code=PublicCapabilitiesChoices.RESEARCHER,
            verified=True,
        )
        wi, steps = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
            num_steps=3,
        )

        updated = reopen_application_workflow(
            wi,
            str(steps[0].id),
            admin_user,
            notes="Correction needed",
        )

        updated.refresh_from_db()
        assert updated.status == WorkflowExecutionStatusChoices.ACTIVE
        assert updated.current_step_id == steps[0].id
        assert updated.assigned_to is None
        assert updated.assignment_status == "unassigned"
        assert updated.completed_at is None
        assert updated.published_at is None

        steps[0].refresh_from_db()
        assert steps[0].status == StepExecutionStatusChoices.IN_PROGRESS
        assert steps[0].assigned_to is None

        steps[1].refresh_from_db()
        assert steps[1].status == StepExecutionStatusChoices.PENDING

        steps[2].refresh_from_db()
        assert steps[2].status == StepExecutionStatusChoices.PENDING

        assert not PublicCapability.objects.filter(
            user=applicant_user,
            capability_code=PublicCapabilitiesChoices.RESEARCHER,
        ).exists()

    def test_reopen_completed_request_data_unpublishes_output(
        self,
        request_data_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        """Reopen from COMPLETED unpublishes request-data outputs."""
        output = RequestDataApplicationOutput.objects.create(
            application=request_data_app,
            output_text="Here is your data.",
            is_published=True,
        )
        wi, steps = _build_workflow_instance(
            request_data_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
            num_steps=3,
        )

        reopen_application_workflow(
            wi,
            str(steps[1].id),
            admin_user,
            notes="Output needs correction",
        )

        output.refresh_from_db()
        assert output.is_published is False

    def test_reopen_rejected_clears_completed_at(
        self,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        """Reopen from REJECTED clears completed_at but does not touch capability."""
        wi, steps = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.REJECTED,
            num_steps=2,
        )

        updated = reopen_application_workflow(
            wi,
            str(steps[0].id),
            admin_user,
            notes="Give another chance",
        )

        updated.refresh_from_db()
        assert updated.status == WorkflowExecutionStatusChoices.ACTIVE
        assert updated.completed_at is None

    def test_reopen_to_middle_step_leaves_upstream_completed(
        self,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        """Upstream steps (lower order) stay COMPLETED."""
        wi, steps = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
            num_steps=3,
        )

        reopen_application_workflow(wi, str(steps[1].id), admin_user)

        steps[0].refresh_from_db()
        assert steps[0].status == StepExecutionStatusChoices.COMPLETED

        steps[1].refresh_from_db()
        assert steps[1].status == StepExecutionStatusChoices.IN_PROGRESS

        steps[2].refresh_from_db()
        assert steps[2].status == StepExecutionStatusChoices.PENDING

    def test_reopen_rejects_submitter_step(
        self,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        """Cannot reopen to the submitter step."""
        wi, steps = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
        )
        submitter_step = StepExecution.objects.create(
            workflow_instance=wi,
            step_name_en="Returned to Submitter",
            step_name_ar="أعيد للمقدم",
            is_submitter_step=True,
            step_order=999,
            status=StepExecutionStatusChoices.COMPLETED,
        )

        with pytest.raises(Exception, match="submitter"):
            reopen_application_workflow(wi, str(submitter_step.id), admin_user)

    def test_reopen_rejects_non_terminal_status(
        self,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        """Cannot reopen an ACTIVE workflow."""
        wi, steps = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.ACTIVE,
        )

        with pytest.raises(Exception, match="completed or rejected"):
            reopen_application_workflow(wi, str(steps[0].id), admin_user)

    def test_reopen_rejects_wrong_instance_step(
        self,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        """Target step from another instance is rejected."""
        wi, _ = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
        )
        other_step = StepExecution.objects.create(
            workflow_instance=WorkflowInstance.objects.create(
                content_type=ContentType.objects.get_for_model(ResearcherApplication),
                object_id="other-object-id",
                workflow=wi.workflow,
                workflow_version=1,
                status=WorkflowExecutionStatusChoices.COMPLETED,
            ),
            step_name_en="Alien Step",
            step_name_ar="خطوة أخرى",
            step_order=1,
            status=StepExecutionStatusChoices.COMPLETED,
        )

        with pytest.raises(Exception, match="not found"):
            reopen_application_workflow(wi, str(other_step.id), admin_user)

    def test_reopen_creates_workflow_audit(
        self,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        """WorkflowAudit row with WORKFLOW_REOPENED is created."""
        wi, steps = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
        )

        reopen_application_workflow(
            wi,
            str(steps[0].id),
            admin_user,
            notes="Fix it",
        )

        audit = WorkflowAudit.objects.filter(
            workflow_instance=wi,
            action_type=ActionAuditTypeChoices.WORKFLOW_REOPENED,
        ).first()
        assert audit is not None
        assert audit.notes == "Fix it"
        assert audit.target_step_id == steps[0].id
        assert audit.data_before["status"] == WorkflowExecutionStatusChoices.COMPLETED
        assert audit.data_after["status"] == WorkflowExecutionStatusChoices.ACTIVE
        assert audit.additional_data["target_step_execution_id"] == str(steps[0].id)

    def test_reopen_creates_centralized_audit_log(
        self,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        """Centralized AuditLog row is created with note in additional_data."""
        wi, steps = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
        )

        reopen_application_workflow(
            wi,
            str(steps[0].id),
            admin_user,
            notes="Needs update",
        )

        ct = ContentType.objects.get_for_model(ResearcherApplication)
        log_entry = AuditLog.objects.filter(
            content_type=ct,
            object_id=str(researcher_app.id),
            action="workflow_reopened",
        ).first()
        assert log_entry is not None
        assert log_entry.additional_data["note"] == "Needs update"
        assert log_entry.additional_data["target_step_execution_id"] == str(steps[0].id)

    def test_reopened_instance_appears_in_review_pool(
        self,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        """After reopen, the instance shows up in get_review_pool for correct role."""
        wi, steps = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
        )

        reopen_application_workflow(wi, str(steps[0].id), admin_user)

        pool = get_review_pool(admin_user)
        assert pool.filter(id=wi.id).exists()


# ---------------------------------------------------------------------------
# get_reopen_target_steps tests
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestGetReopenTargetSteps:
    """Tests for get_reopen_target_steps helper."""

    def test_excludes_submitter_step(
        self,
        researcher_app,
        applicant_user,
        reviewer_role,
    ):
        wi, steps = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
        )
        StepExecution.objects.create(
            workflow_instance=wi,
            step_name_en="Returned to Submitter",
            step_name_ar="أعيد",
            is_submitter_step=True,
            step_order=999,
            status=StepExecutionStatusChoices.COMPLETED,
        )

        targets = get_reopen_target_steps(wi)
        assert all(not s.is_submitter_step for s in targets)
        assert targets.count() == len(steps)


# ---------------------------------------------------------------------------
# API endpoint tests
# ---------------------------------------------------------------------------

factory = APIRequestFactory()


def _reopen_targets_request(user, pk, *, enable_perms=True):
    url = reverse("workflow-instance-reopen-targets", kwargs={"pk": pk})
    request = factory.get(url)
    force_authenticate(request, user=user)
    request.access_context = "EMPLOYEE"
    return WorkflowReopenTargetsView.as_view()(request, pk=pk)


def _reopen_request(user, pk, data, *, enable_perms=True):
    url = reverse("workflow-instance-reopen", kwargs={"pk": pk})
    request = factory.post(url, data, format="json")
    force_authenticate(request, user=user)
    request.access_context = "EMPLOYEE"
    return WorkflowReopenView.as_view()(request, pk=pk)


@pytest.mark.django_db
class TestWorkflowReopenTargetsEndpoint:
    """Tests for GET .../instances/<pk>/reopen-targets/."""

    def test_returns_eligible_steps(
        self,
        settings,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        settings.ENABLE_PERMISSIONS = True
        wi, steps = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
        )

        resp = _reopen_targets_request(admin_user, str(wi.id))
        assert resp.status_code == status.HTTP_200_OK
        assert len(resp.data) == len(steps)
        assert all(s["id"] for s in resp.data)

    def test_rejects_non_terminal_instance(
        self,
        settings,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        settings.ENABLE_PERMISSIONS = True
        wi, _ = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.ACTIVE,
        )

        resp = _reopen_targets_request(admin_user, str(wi.id))
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_denied_without_permission(
        self,
        settings,
        researcher_app,
        applicant_user,
        unprivileged_user,
        reviewer_role,
    ):
        settings.ENABLE_PERMISSIONS = True
        wi, _ = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
        )

        resp = _reopen_targets_request(unprivileged_user, str(wi.id))
        assert resp.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
class TestWorkflowReopenEndpoint:
    """Tests for POST .../instances/<pk>/reopen/."""

    def test_successful_reopen(
        self,
        settings,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        settings.ENABLE_PERMISSIONS = True
        wi, steps = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
        )

        resp = _reopen_request(
            admin_user,
            str(wi.id),
            {
                "target_step_execution_id": str(steps[0].id),
                "notes": "Please fix",
            },
        )
        assert resp.status_code == status.HTTP_200_OK
        assert resp.data["status"] == WorkflowExecutionStatusChoices.ACTIVE

    def test_reopen_without_notes(
        self,
        settings,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        settings.ENABLE_PERMISSIONS = True
        wi, steps = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
        )

        resp = _reopen_request(
            admin_user,
            str(wi.id),
            {
                "target_step_execution_id": str(steps[0].id),
            },
        )
        assert resp.status_code == status.HTTP_200_OK

    def test_reopen_submitter_step_rejected(
        self,
        settings,
        researcher_app,
        applicant_user,
        admin_user,
        reviewer_role,
    ):
        settings.ENABLE_PERMISSIONS = True
        wi, _ = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
        )
        submitter = StepExecution.objects.create(
            workflow_instance=wi,
            step_name_en="Returned to Submitter",
            step_name_ar="أعيد",
            is_submitter_step=True,
            step_order=999,
            status=StepExecutionStatusChoices.COMPLETED,
        )

        resp = _reopen_request(
            admin_user,
            str(wi.id),
            {
                "target_step_execution_id": str(submitter.id),
            },
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_denied_without_permission(
        self,
        settings,
        researcher_app,
        applicant_user,
        unprivileged_user,
        reviewer_role,
    ):
        settings.ENABLE_PERMISSIONS = True
        wi, steps = _build_workflow_instance(
            researcher_app,
            applicant_user,
            reviewer_role,
            instance_status=WorkflowExecutionStatusChoices.COMPLETED,
        )

        resp = _reopen_request(
            unprivileged_user,
            str(wi.id),
            {
                "target_step_execution_id": str(steps[0].id),
            },
        )
        assert resp.status_code == status.HTTP_403_FORBIDDEN
