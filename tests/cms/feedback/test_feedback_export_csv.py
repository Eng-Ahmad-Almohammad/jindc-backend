import pytest
from rest_framework.test import APIRequestFactory, force_authenticate

from cms.feedback.models import Feedback, FeedbackCategory, FeedbackStatus
from cms.feedback.views import FeedbackAdminExportCSVView
from identity.models import IdentityProviderAccount, Permission, ProvidersChoices, Role, RolePermission, User, UserRole


@pytest.mark.django_db
def test_feedback_admin_export_csv_streams_csv_permissions_disabled(
    api_client, settings
):
    settings.ENABLE_PERMISSIONS = False

    cat = FeedbackCategory.objects.create(
        name_en="Technical",
        name_ar="تقني",
        description_en="Tech issues",
        description_ar="مشاكل تقنية",
    )
    fb1 = Feedback.objects.create(
        name="Alice",
        email="alice@example.com",
        category=cat,
        subject="S1",
        feedback="F1",
        status=FeedbackStatus.OPEN,
    )
    Feedback.objects.create(
        name="Bob",
        email="bob@example.com",
        category=cat,
        subject="S2",
        feedback="F2",
        status=FeedbackStatus.CLOSED,
    )

    response = api_client.get("/api/v1/cms/feedback/admin/export/csv/?status=open")
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")
    assert "attachment;" in response["Content-Disposition"]

    body = b"".join(response.streaming_content).decode("utf-8")
    lines = [line for line in body.splitlines() if line.strip()]
    assert (
        lines[0].lstrip("\ufeff").startswith("id,reference_number,status,category_id")
    )
    # Only open row should be present
    assert fb1.reference_number in body
    assert "closed" not in "\n".join(lines[1:])


@pytest.mark.django_db
def test_feedback_admin_export_csv_requires_permission_when_enabled(settings):
    settings.ENABLE_PERMISSIONS = True

    # Create a user with EMPLOYEE context + read_feedback permission
    user = User.objects.create_user(
        email="feedback_admin@example.com",
        password="testpass123",
        full_name="Feedback Admin",
        is_active=True,
    )
    IdentityProviderAccount.objects.create(
        user=user,
        provider=ProvidersChoices.LOCAL,
        allows_employee_context=True,
        allows_citizen_context=False,
        is_active=True,
    )
    role = Role.objects.create(
        name="Feedback Reader",
        name_ar="قارئ الملاحظات",
        description="Can read feedback",
        is_active=True,
    )
    perm, _ = Permission.objects.get_or_create(
        code="cms.feedback.export_feedback",
        defaults={
            "description_en": "Permission to export feedback as CSV",
            "description_ar": "صلاحية تصدير الملاحظات كملف CSV",
        },
    )
    RolePermission.objects.create(role=role, permission=perm)
    UserRole.objects.create(user=user, role=role)

    cat = FeedbackCategory.objects.create(
        name_en="General",
        name_ar="عام",
        description_en="General",
        description_ar="عام",
    )
    Feedback.objects.create(
        name="Alice",
        email="alice@example.com",
        category=cat,
        subject="S1",
        feedback="F1",
        status=FeedbackStatus.OPEN,
    )

    factory = APIRequestFactory()
    request = factory.get("/api/v1/cms/feedback/admin/export/csv/")
    request.access_context = "EMPLOYEE"
    force_authenticate(request, user=user)

    response = FeedbackAdminExportCSVView.as_view()(request)
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/csv")

    # Smoke-check that at least the header and one row are produced
    body = b"".join(response.streaming_content).decode("utf-8")
    assert "reference_number" in body.splitlines()[0].lstrip("\ufeff")
