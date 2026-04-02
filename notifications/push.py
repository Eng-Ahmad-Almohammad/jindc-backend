"""Firebase Cloud Messaging (FCM HTTP v1) push delivery."""

from __future__ import annotations

import logging
from pathlib import Path

from django.conf import settings

from notifications.models import DeviceToken, Notification

logger = logging.getLogger(__name__)


def _should_deactivate_fcm_token(exc: BaseException) -> bool:
    """Heuristic: permanent token invalidation vs transient errors."""
    text = f"{type(exc).__name__} {exc}".lower()
    markers = (
        "not found",
        "unregistered",
        "registration-token-not-registered",
        "requested entity was not found",
        "invalid-argument",
        "invalid registration",
    )
    return any(m in text for m in markers)


def _ensure_firebase_app() -> object | None:
    """Initialize Firebase app once; return None if not configured."""
    import firebase_admin
    from firebase_admin import credentials

    if firebase_admin._apps:
        return firebase_admin.get_app()

    cred_path = (getattr(settings, "FIREBASE_CREDENTIALS_PATH", None) or "").strip()
    if not cred_path:
        logger.warning("Push skipped: FIREBASE_CREDENTIALS_PATH is not set")
        return None

    path = Path(cred_path)
    if not path.is_file():
        logger.warning(
            "Push skipped: FIREBASE_CREDENTIALS_PATH is not a file: %s",
            cred_path,
        )
        return None

    cred = credentials.Certificate(str(path))
    return firebase_admin.initialize_app(cred)


def _deliver_fcm_to_device(
    app: object,
    *,
    registration_token: str,
    title: str,
    body: str,
    notification_id: str,
    notification_type: str,
) -> str:
    """Build and send one FCM message (isolated so tests can mock without firebase_admin)."""
    from firebase_admin import messaging

    message = messaging.Message(
        token=registration_token,
        notification=messaging.Notification(title=title, body=body),
        data={
            "notification_id": notification_id,
            "notification_type": str(notification_type),
        },
    )
    return messaging.send(message, app=app)


class PushBackend:
    """Send FCM notifications to the user's active device tokens."""

    def send(self: PushBackend, notification: Notification) -> bool:
        """Send push notification; return True if at least one device accepted the message."""
        app = _ensure_firebase_app()
        if app is None:
            return False

        devices = list(
            DeviceToken.objects.filter(
                user_id=notification.user_id,
                is_active=True,
            ).only("id", "token"),
        )
        if not devices:
            logger.warning(
                "Skipping push notification %s: user has no active device tokens",
                notification.id,
            )
            return False

        title = (notification.title_en or "").strip() or "Notification"
        body = (notification.message_en or "").strip()
        if len(body) > 1024:
            body = body[:1021] + "..."

        nid = str(notification.id)
        ntype = str(notification.notification_type)

        any_ok = False
        for device in devices:
            try:
                _deliver_fcm_to_device(
                    app,
                    registration_token=device.token,
                    title=title,
                    body=body,
                    notification_id=nid,
                    notification_type=ntype,
                )
                any_ok = True
            except Exception as exc:  # noqa: BLE001
                logger.error(
                    "FCM send failed for notification %s token id=%s: %s",
                    notification.id,
                    device.id,
                    exc,
                    exc_info=True,
                )
                if _should_deactivate_fcm_token(exc):
                    DeviceToken.objects.filter(pk=device.pk).update(is_active=False)

        return any_ok
