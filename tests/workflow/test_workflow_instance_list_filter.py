"""Tests for WorkflowInstanceListFilter (applications list)."""

from __future__ import annotations

import pytest
from django.contrib.contenttypes.models import ContentType

from applications.models import Directorate, RequestDataApplication, ResearcherApplication
from cms.service_instructions.models import ServiceChoices, ServiceInstruction
from identity.models import User
from workflow.filters import WorkflowInstanceListFilter
from workflow.models import Workflow, WorkflowExecutionStatusChoices, WorkflowInstance


@pytest.fixture()
def applicant_a(db) -> User:
    return User.objects.create_user(
        email="alice@example.com",
        password="x",
        full_name="Alice Applicant",
        is_active=True,
    )


@pytest.fixture()
def applicant_b(db) -> User:
    return User.objects.create_user(
        email="bob@example.com",
        password="x",
        full_name="Bob Builder",
        is_active=True,
    )


@pytest.fixture()
def directorate(db) -> Directorate:
    return Directorate.objects.create(
        name_ar="مديرية",
        name_en="Stats Directorate",
        is_active=True,
    )


@pytest.fixture()
def si_researcher(db) -> ServiceInstruction:
    si, _ = ServiceInstruction.objects.get_or_create(
        service=ServiceChoices.TRANSFER_TO_RESEARCHER,
        defaults={"text_ar": "ت", "text_en": "T"},
    )
    return si


@pytest.fixture()
def si_request_data(db) -> ServiceInstruction:
    si, _ = ServiceInstruction.objects.get_or_create(
        service=ServiceChoices.STATISTICAL_DATA_REQUEST,
        defaults={"text_ar": "ت", "text_en": "T"},
    )
    return si


def _workflow() -> Workflow:
    return Workflow.objects.create(name_en="App WF", name_ar="سير")


@pytest.mark.django_db
def test_search_matches_request_data_and_researcher_separately_by_content_type(
    applicant_a,
    applicant_b,
    directorate,
    si_researcher,
    si_request_data,
):
    wf = _workflow()
    rda_ct = ContentType.objects.get_for_model(RequestDataApplication)
    ra_ct = ContentType.objects.get_for_model(ResearcherApplication)

    rda = RequestDataApplication.objects.create(
        user=applicant_a,
        details="UniqueRdaDetailsToken",
        reason="studies_and_research",
        directorate=directorate,
        terms_accepted=True,
        service_instruction=si_request_data,
    )
    ra = ResearcherApplication.objects.create(
        user=applicant_b,
        reason="UniqueRaReasonToken",
        terms_accepted=True,
        proof_document="p.pdf",
        service_instruction=si_researcher,
    )

    wi_rda = WorkflowInstance.objects.create(
        content_type=rda_ct,
        object_id=str(rda.id),
        workflow=wf,
        workflow_version=1,
        status=WorkflowExecutionStatusChoices.ACTIVE,
        submitted_by=applicant_a,
    )
    wi_ra = WorkflowInstance.objects.create(
        content_type=ra_ct,
        object_id=str(ra.id),
        workflow=wf,
        workflow_version=1,
        status=WorkflowExecutionStatusChoices.ACTIVE,
        submitted_by=applicant_b,
    )

    base = WorkflowInstance.objects.filter(
        content_type__in=[rda_ct, ra_ct],
    )

    f = WorkflowInstanceListFilter(
        data={"search": "UniqueRdaDetailsToken"},
        queryset=base,
    )
    assert f.is_valid()
    assert list(f.qs.values_list("id", flat=True)) == [wi_rda.id]

    f2 = WorkflowInstanceListFilter(
        data={"search": "UniqueRaReasonToken"},
        queryset=base,
    )
    assert f2.is_valid()
    assert list(f2.qs.values_list("id", flat=True)) == [wi_ra.id]


@pytest.mark.django_db
def test_application_state_open_and_closed(
    applicant_a,
    directorate,
    si_request_data,
):
    wf = _workflow()
    rda_ct = ContentType.objects.get_for_model(RequestDataApplication)
    rda_open = RequestDataApplication.objects.create(
        user=applicant_a,
        details="x",
        reason="studies_and_research",
        directorate=directorate,
        terms_accepted=True,
        service_instruction=si_request_data,
    )
    rda_closed = RequestDataApplication.objects.create(
        user=applicant_a,
        details="y",
        reason="other",
        directorate=directorate,
        terms_accepted=True,
        service_instruction=si_request_data,
    )
    wi_open = WorkflowInstance.objects.create(
        content_type=rda_ct,
        object_id=str(rda_open.id),
        workflow=wf,
        workflow_version=1,
        status=WorkflowExecutionStatusChoices.SUBMITTED,
        submitted_by=applicant_a,
    )
    wi_closed = WorkflowInstance.objects.create(
        content_type=rda_ct,
        object_id=str(rda_closed.id),
        workflow=wf,
        workflow_version=1,
        status=WorkflowExecutionStatusChoices.REJECTED,
        submitted_by=applicant_a,
    )

    base = WorkflowInstance.objects.filter(id__in=[wi_open.id, wi_closed.id])

    f_open = WorkflowInstanceListFilter(
        data={"application_state": "open"},
        queryset=base,
    )
    assert f_open.is_valid()
    assert set(f_open.qs.values_list("id", flat=True)) == {wi_open.id}

    f_closed = WorkflowInstanceListFilter(
        data={"application_state": "closed"},
        queryset=base,
    )
    assert f_closed.is_valid()
    assert set(f_closed.qs.values_list("id", flat=True)) == {wi_closed.id}
