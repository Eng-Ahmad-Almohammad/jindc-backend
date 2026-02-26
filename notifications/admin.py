"""Admin configuration for notifications."""

from django.contrib import admin

from notifications.models import DeviceToken, Notification, NotificationPreference


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    """Admin for Notification."""

    list_display = (
        "id",
        "user",
        "notification_type",
        "is_read",
        "created_at",
        "sent_at",
    )
    list_filter = ("notification_type", "is_read", "created_at")
    search_fields = ("title_en", "title_ar", "message_en", "message_ar", "user__email")
    readonly_fields = ("created_at", "updated_at", "sent_at", "read_at")


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    """Admin for NotificationPreference."""

    list_display = (
        "user",
        "email_enabled",
        "in_app_enabled",
        "sms_enabled",
        "push_enabled",
    )
    search_fields = ("user__email", "user__full_name")


@admin.register(DeviceToken)
class DeviceTokenAdmin(admin.ModelAdmin):
    """Admin for DeviceToken."""

    list_display = ("user", "platform", "is_active", "created_at")
    list_filter = ("platform", "is_active")
    search_fields = ("user__email", "token")
