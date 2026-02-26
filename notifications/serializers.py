"""Serializers for notifications APIs."""

from __future__ import annotations

from rest_framework import serializers

from notifications.models import Notification, NotificationPreference


class NotificationSerializer(serializers.ModelSerializer):
    """Serializer for notifications."""

    class Meta:
        """Meta options."""

        model = Notification
        fields = [
            "id",
            "notification_type",
            "title_en",
            "title_ar",
            "message_en",
            "message_ar",
            "channels",
            "sent_channels",
            "failed_channels",
            "is_read",
            "read_at",
            "sent_at",
            "metadata",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "sent_channels",
            "failed_channels",
            "sent_at",
            "created_at",
            "updated_at",
        ]


class NotificationMarkReadSerializer(serializers.Serializer):
    """Serializer for mark-read requests."""

    notification_ids = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_empty=False,
    )
    mark_all = serializers.BooleanField(default=False)


class NotificationPreferenceSerializer(serializers.ModelSerializer):
    """Serializer for user preferences."""

    class Meta:
        """Meta options."""

        model = NotificationPreference
        fields = [
            "email_enabled",
            "in_app_enabled",
            "sms_enabled",
            "push_enabled",
            "type_preferences",
        ]
