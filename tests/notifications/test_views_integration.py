"""Integration tests for notifications API views."""

from __future__ import annotations

import pytest
from django.urls import reverse
from rest_framework import status

from notifications.models import DeviceToken, Notification, NotificationType


@pytest.mark.django_db
def test_notifications_list_requires_authentication(api_client):
    """List endpoint requires authentication."""
    response = api_client.get(reverse("notification-list"))
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_notifications_list_returns_only_current_user_notifications(
    authenticated_api_client,
    user,
):
    """List endpoint should only include current user's notifications."""
    from identity.models import User

    other_user = User.objects.create_user(
        email="other-notif-user@example.com",
        password="testpass123",
        full_name="Other User",
    )
    Notification.objects.create(
        user=user,
        notification_type=NotificationType.WORKFLOW_ASSIGNED,
        title_en="Mine",
        title_ar="لي",
        message_en="Mine",
        message_ar="لي",
        channels=["in_app"],
    )
    Notification.objects.create(
        user=other_user,
        notification_type=NotificationType.WORKFLOW_ASSIGNED,
        title_en="Other",
        title_ar="غيري",
        message_en="Other",
        message_ar="غيري",
        channels=["in_app"],
    )

    response = authenticated_api_client.get(reverse("notification-list"))
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body["success"] is True
    assert body["data"]["count"] == 1


@pytest.mark.django_db
def test_mark_read_updates_target_notification(
    authenticated_api_client, sample_notification
):
    """Mark-read endpoint marks selected IDs as read."""
    response = authenticated_api_client.post(
        reverse("notification-mark-read"),
        data={"notification_ids": [str(sample_notification.id)]},
        format="json",
    )

    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body["success"] is True
    assert body["data"]["updated"] == 1
    sample_notification.refresh_from_db()
    assert sample_notification.is_read is True


@pytest.mark.django_db
def test_preferences_endpoint_get_and_patch(authenticated_api_client):
    """Preferences endpoint should support retrieve and update."""
    get_response = authenticated_api_client.get(reverse("notification-preferences"))
    assert get_response.status_code == status.HTTP_200_OK
    assert get_response.json()["data"]["email_enabled"] is True

    patch_response = authenticated_api_client.patch(
        reverse("notification-preferences"),
        data={"email_enabled": False},
        format="json",
    )
    assert patch_response.status_code == status.HTTP_200_OK
    assert patch_response.json()["data"]["email_enabled"] is False


@pytest.mark.django_db
def test_device_token_register_and_unregister(authenticated_api_client, user):
    """POST upserts an FCM token; DELETE deactivates it for the current user."""
    url = reverse("notification-device-tokens")
    response = authenticated_api_client.post(
        url,
        data={"token": "fcm-token-abc", "platform": "android"},
        format="json",
    )
    assert response.status_code == status.HTTP_204_NO_CONTENT
    row = DeviceToken.objects.get(token="fcm-token-abc")
    assert row.user_id == user.id
    assert row.is_active is True

    del_response = authenticated_api_client.delete(
        url,
        data={"token": "fcm-token-abc"},
        format="json",
    )
    assert del_response.status_code == status.HTTP_204_NO_CONTENT
    row.refresh_from_db()
    assert row.is_active is False
