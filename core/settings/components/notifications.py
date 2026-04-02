"""Notification settings for the core django project."""

import os

import environ

from core.settings.common import BASE_DIR

environ.Env.read_env(os.path.join(BASE_DIR, ".env"))
env = environ.Env(
    NOTIFICATION_EMAIL_ENABLED=(bool, True),
    NOTIFICATION_IN_APP_ENABLED=(bool, True),
    NOTIFICATION_SMS_ENABLED=(bool, True),
    NOTIFICATION_PUSH_ENABLED=(bool, True),
    NOTIFICATION_PREFERENCES_CACHE_TIMEOUT=(int, 300),
    NOTIFICATION_BATCH_SIZE=(int, 10),
    NOTIFICATION_EMAIL_BRAND_CHIP=(str, "JINDC"),
    SMS_API_BASE_URL=(str, ""),
    SMS_API_USERNAME=(str, ""),
    SMS_API_PASSWORD=(str, ""),
    FIREBASE_CREDENTIALS_PATH=(str, ""),
)

NOTIFICATION_EMAIL_ENABLED = env("NOTIFICATION_EMAIL_ENABLED")
NOTIFICATION_IN_APP_ENABLED = env("NOTIFICATION_IN_APP_ENABLED")
NOTIFICATION_SMS_ENABLED = env("NOTIFICATION_SMS_ENABLED")
NOTIFICATION_PUSH_ENABLED = env("NOTIFICATION_PUSH_ENABLED")
NOTIFICATION_PREFERENCES_CACHE_TIMEOUT = env("NOTIFICATION_PREFERENCES_CACHE_TIMEOUT")
NOTIFICATION_BATCH_SIZE = env("NOTIFICATION_BATCH_SIZE")

NOTIFICATION_EMAIL_BRAND_CHIP = env("NOTIFICATION_EMAIL_BRAND_CHIP")

# Private SMS gateway.
SMS_API_BASE_URL = env("SMS_API_BASE_URL")
SMS_API_USERNAME = env("SMS_API_USERNAME")
SMS_API_PASSWORD = env("SMS_API_PASSWORD")

# Firebase Cloud Messaging (service account JSON path).
FIREBASE_CREDENTIALS_PATH = env("FIREBASE_CREDENTIALS_PATH")

# Email theme aligned with frontend :root tokens. Use solid colors + tables +
# inline styles so Outlook (Word engine) renders reliably (no CSS gradients).
NOTIFICATION_EMAIL_THEME = {
    "page_bg": "#eef1f0",  # --color-gray-4
    "card_bg": "#ffffff",
    "card_border": "#d2d6db",  # --color-gray-12
    "header_bg": "#236962",  # --color-green-1
    "header_text": "#f3f4f6",  # --color-gray-10 (off-white, not #fff)
    "header_subtitle": "#e3f6f4",  # --color-gray-6
    "brand_chip_bg": "#3aafa4",  # --color-green-2
    "brand_chip_text": "#061210",  # --color-black-1 (readable on teal chip)
    "brand_chip_border": "#7ecbc4",  # --color-green-3
    "text_body": "#4c5756",  # --color-gray-7 (neutral body, not black)
    "text_muted": "#7f8a89",  # --color-gray-3
    "divider": "#e5e7eb",  # --color-gray-9
    "otp_bg": "#e3f6f4",  # --color-gray-6
    "otp_border": "#3aafa4",  # --color-green-2
    "otp_label": "#697170",  # --color-gray-2
    "otp_code": "#236962",  # --color-green-1
    "note_bg": "#f3f4f6",  # --color-gray-10
    "note_border": "#3aafa4",  # --color-green-2
    "note_text": "#394140",  # --color-gray-1
    "accent": "#c56a5a",  # --color-orange-1 (optional CTAs)
}

NOTIFICATION_DEFAULT_CHANNELS = {
    "workflow_submitted": ["in_app", "email", "push"],
    "workflow_ready_for_review": ["in_app", "email", "push"],
    "workflow_assigned": ["in_app", "email", "push"],
    "workflow_approved": ["in_app", "email", "push"],
    "workflow_rejected": ["in_app", "email", "push"],
    "workflow_cancelled": ["in_app", "email", "push"],
    "workflow_returned": ["in_app", "email", "push"],
    "workflow_status_change": ["in_app", "email", "push"],
    "feedback_received": ["in_app", "email", "push"],
    "topic_updated": ["in_app", "email", "push"],
    "topic_section_updated": ["in_app", "email", "push"],
    "topic_folder_updated": ["in_app", "email", "push"],
    "topic_dataset_updated": ["in_app", "email", "push"],
    "topic_kpi_updated": ["in_app", "email", "push"],
    "topic_kpi_trends_updated": ["in_app", "email", "push"],
    "topic_dashboard_updated": ["in_app", "email", "push"],
    "topic_calendar_event_updated": ["in_app", "email", "push"],
    "calendar_event_reminder": ["in_app", "email", "push"],
}
