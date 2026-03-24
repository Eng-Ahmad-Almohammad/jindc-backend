"""HTML email rendering for notification emails."""

from __future__ import annotations

from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import escape
from django.utils.safestring import mark_safe

from notifications.models import Notification, NotificationType

_TEMPLATE = "notifications/email/base.html"

_OTP_TYPES = frozenset(
    {
        NotificationType.REGISTRATION_OTP,
        NotificationType.LOGIN_OTP,
        NotificationType.PASSWORD_RESET_OTP,
    },
)

_DEFAULT_THEME = {
    "page_bg": "#eef1f0",
    "card_bg": "#ffffff",
    "card_border": "#d2d6db",
    "header_bg": "#236962",
    "header_text": "#f3f4f6",
    "header_subtitle": "#e3f6f4",
    "brand_chip_bg": "#3aafa4",
    "brand_chip_text": "#061210",
    "brand_chip_border": "#7ecbc4",
    "text_body": "#4c5756",
    "text_muted": "#7f8a89",
    "divider": "#e5e7eb",
    "otp_bg": "#e3f6f4",
    "otp_border": "#3aafa4",
    "otp_label": "#697170",
    "otp_code": "#236962",
    "note_bg": "#f3f4f6",
    "note_border": "#3aafa4",
    "note_text": "#394140",
    "accent": "#c56a5a",
}

DISCLAIMER_EN = (
    "If you received this message by mistake and you are not the intended "
    "recipient, please ignore it and do not use its content, and we apologize "
    "for any inconvenience that may have occurred."
)
DISCLAIMER_AR = (
    "في حال وصلتك هذه الرسالة عن طريق الخطأ ولم تكن أنت المقصود بها، "
    "نرجو التكرم بتجاهلها وعدم استخدام محتواها، ونعتذر عن أي إزعاج قد يكون حصل"
)


def _safe_linebreaks(text: str) -> str:
    """Escape text and convert newlines to <br> (no outer <p> to avoid invalid nesting)."""
    return mark_safe(escape(text).replace("\n", "<br>"))


def _strip_otp_from_message(message: str, otp_code: str) -> str:
    """Remove the raw OTP code from message text (it's shown in its own styled box)."""
    return message.replace(otp_code, "").strip()


def build_email_context(notification: Notification) -> dict:
    """Build template context from a persisted Notification."""
    theme = {**_DEFAULT_THEME, **getattr(settings, "NOTIFICATION_EMAIL_THEME", {})}
    brand_chip = getattr(settings, "NOTIFICATION_EMAIL_BRAND_CHIP", "JINDC")

    ntype = notification.notification_type
    otp_code = notification.metadata.get("otp_code") if ntype in _OTP_TYPES else None

    message_en = notification.message_en
    message_ar = notification.message_ar
    if otp_code:
        message_en = _strip_otp_from_message(message_en, otp_code)
        message_ar = _strip_otp_from_message(message_ar, otp_code)

    return {
        "title": f"{notification.title_en} | {notification.title_ar}",
        "heading_en": notification.title_en,
        "heading_ar": notification.title_ar,
        "body_en": _safe_linebreaks(message_en),
        "body_ar": _safe_linebreaks(message_ar),
        "otp_code": otp_code or "",
        "note_en": "",
        "note_ar": "",
        "disclaimer_en": DISCLAIMER_EN,
        "disclaimer_ar": DISCLAIMER_AR,
        "brand_chip": brand_chip,
        "theme": theme,
    }


def render_notification_email_html(notification: Notification) -> str:
    """Render styled HTML for a notification email."""
    context = build_email_context(notification)
    return render_to_string(_TEMPLATE, context)
