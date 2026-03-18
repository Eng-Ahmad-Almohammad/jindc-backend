"""Read-only Django admin for the centralized audit trail."""

from django.contrib import admin

from audit.models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Read-only admin for AuditLog entries."""

    list_display = (
        "timestamp",
        "actor",
        "action",
        "module",
        "result",
        "object_id",
        "source_ip",
    )
    list_filter = ("module", "action", "result")
    search_fields = ("object_id", "action", "actor__full_name", "actor__email")
    readonly_fields = (
        "id",
        "actor",
        "action",
        "timestamp",
        "module",
        "source_ip",
        "user_agent",
        "result",
        "content_type",
        "object_id",
        "data_before",
        "data_after",
        "additional_data",
        "created_at",
        "updated_at",
    )
    ordering = ("-timestamp",)

    def has_add_permission(
        self: "AuditLogAdmin",
        request: object,
    ) -> bool:  # noqa: ARG002
        """Prevent creating audit entries via admin."""
        return False

    def has_change_permission(  # noqa: ARG002
        self: "AuditLogAdmin",
        request: object,
        obj: object = None,
    ) -> bool:
        """Prevent editing audit entries via admin."""
        return False

    def has_delete_permission(  # noqa: ARG002
        self: "AuditLogAdmin",
        request: object,
        obj: object = None,
    ) -> bool:
        """Prevent deleting audit entries via admin."""
        return False
