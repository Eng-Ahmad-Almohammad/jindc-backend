"""Tests for HTML email rendering and notification email metadata."""

from __future__ import annotations

from types import SimpleNamespace
from unittest import mock

from notifications.email_rendering import build_email_context, render_notification_email_html
from notifications.models import NotificationType
from notifications.services import _merge_email_metadata, create_notification


def _notification_stub(
    *,
    ntype: str,
    title_en: str = "T",
    title_ar: str = "ع",
    message_en: str = "English.",
    message_ar: str = "عربي.",
    metadata: dict | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        notification_type=ntype,
        title_en=title_en,
        title_ar=title_ar,
        message_en=message_en,
        message_ar=message_ar,
        metadata=metadata or {},
    )


def test_merge_email_metadata_includes_otp() -> None:
    merged = _merge_email_metadata(
        {"other": 1},
        {"otp_code": "987654", "ignored": "x"},
    )
    assert merged["other"] == 1
    assert merged["otp_code"] == "987654"
    assert "ignored" not in merged


def test_merge_email_metadata_includes_sms_body() -> None:
    merged = _merge_email_metadata(
        None,
        {"otp_code": "111", "sms_body": "Code 111"},
    )
    assert merged["otp_code"] == "111"
    assert merged["sms_body"] == "Code 111"


def test_merge_email_metadata_empty() -> None:
    assert _merge_email_metadata(None, None) == {}
    assert _merge_email_metadata({}, {}) == {}


def test_render_html_shows_otp_box_for_otp_type() -> None:
    n = _notification_stub(
        ntype=NotificationType.LOGIN_OTP,
        title_en="Login code",
        title_ar="رمز الدخول",
        message_en="Your code is 111222\n\nExpires soon.",
        message_ar="الرمز 111222\n\nينتهي قريباً.",
        metadata={"otp_code": "111222"},
    )
    html = render_notification_email_html(n)  # type: ignore[arg-type]
    assert "Verification Code · رمز التحقق" in html
    assert "111222" in html
    assert "<script>" not in html.lower()


def test_render_html_no_otp_box_for_workflow() -> None:
    n = _notification_stub(
        ntype=NotificationType.WORKFLOW_REOPENED,
        title_en="Reopened",
        title_ar="أعيد فتحه",
        message_en="English body.",
        message_ar="نص عربي.",
        metadata={},
    )
    html = render_notification_email_html(n)  # type: ignore[arg-type]
    assert "Verification Code · رمز التحقق" not in html


def test_render_escapes_xss_in_message() -> None:
    n = _notification_stub(
        ntype=NotificationType.WORKFLOW_SUBMITTED,
        message_en="<script>alert(1)</script>",
        message_ar="ok",
    )
    html = render_notification_email_html(n)  # type: ignore[arg-type]
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_build_email_context_otp_still_in_metadata() -> None:
    n = _notification_stub(
        ntype=NotificationType.LOGIN_OTP,
        metadata={"otp_code": "000000"},
    )
    ctx = build_email_context(n)  # type: ignore[arg-type]
    assert ctx["otp_code"] == "000000"


def test_create_notification_merges_otp_into_metadata() -> None:
    """metadata passed to ORM includes otp_code from template_context."""
    user = mock.Mock()
    user.id = "01hztestuser"
    user.email = "merge_otp@example.com"
    user.phone_number = None

    created: dict = {}

    def _capture_create(**kwargs: object) -> mock.Mock:
        created.update(kwargs)
        m = mock.Mock()
        m.id = "01hztestmerge"
        return m

    pref = mock.Mock(
        email_enabled=True,
        in_app_enabled=True,
        sms_enabled=False,
        push_enabled=False,
    )

    with (
        mock.patch(
            "notifications.services.Notification.objects.create",
            side_effect=_capture_create,
        ),
        mock.patch(
            "notifications.services.get_user_preferences",
            return_value=pref,
        ),
        mock.patch("notifications.services.transaction.on_commit", lambda fn: None),
        mock.patch("notifications.services.send_notification_async.delay"),
    ):
        create_notification(
            user=user,  # type: ignore[arg-type]
            notification_type=NotificationType.LOGIN_OTP,
            channels=["in_app"],
            template_context={"otp_code": "777888"},
        )

    assert created.get("metadata", {}).get("otp_code") == "777888"
