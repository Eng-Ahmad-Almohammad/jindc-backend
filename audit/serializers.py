"""Serializers for the audit app read API."""

from __future__ import annotations

from typing import Any

from django.contrib.contenttypes.models import ContentType
from rest_framework import serializers

from audit.models import AuditLog
from audit.utils import sanitize_audit_log_json_payloads


class AuditLogActorSerializer(serializers.Serializer):
    """Lightweight actor representation for audit log responses."""

    id = serializers.CharField()
    full_name = serializers.CharField()
    email = serializers.EmailField(allow_null=True)


class ScrubJsonKeysMixin:
    """Response-scrubber that removes configured keys from JSON payloads.

    Intended to be mixed into DRF serializers that expose JSONField values
    (directly or via diffs/snapshots).
    """

    _json_fields_to_scrub: tuple[str, ...] = ()

    def to_representation(
        self: Any,
        instance: Any,
    ) -> dict[str, Any]:
        """Remove excluded keys from JSON payloads (and module-specific transforms)."""
        rep = super().to_representation(instance)
        if not any(k in rep for k in self._json_fields_to_scrub):
            return rep
        module = getattr(instance, "module", "") or ""
        before = rep.get("data_before")
        after = rep.get("data_after")
        extra = rep.get("additional_data")
        b, a, e = sanitize_audit_log_json_payloads(
            module,
            before if before is not None else {},
            after if after is not None else {},
            extra if extra is not None else {},
        )
        if "data_before" in rep:
            rep["data_before"] = b
        if "data_after" in rep:
            rep["data_after"] = a
        if "additional_data" in rep:
            rep["additional_data"] = e
        return rep


class AuditLogListSerializer(ScrubJsonKeysMixin, serializers.ModelSerializer):
    """List serializer for AuditLog."""

    actor = serializers.SerializerMethodField()
    module_display = serializers.CharField(source="get_module_display", read_only=True)
    content_type_model = serializers.SerializerMethodField()

    # If we later expose JSONField payloads in the list view, scrub them too.
    _json_fields_to_scrub = ("data_before", "data_after", "additional_data")

    class Meta:
        """Meta options."""

        model = AuditLog
        fields = [
            "id",
            "timestamp",
            "actor",
            "action",
            "module",
            "module_display",
            "result",
            "content_type",
            "content_type_model",
            "object_id",
            "source_ip",
        ]

    def get_actor(
        self: "AuditLogListSerializer",
        obj: AuditLog,
    ) -> dict[str, Any] | None:
        """Return lightweight actor representation (or None for system actions)."""
        if not obj.actor:
            return None
        return {
            "id": str(obj.actor.id),
            "full_name": obj.actor.full_name,
            "email": obj.actor.email,
        }

    def get_content_type_model(
        self: "AuditLogListSerializer",
        obj: AuditLog,
    ) -> str | None:
        """Return ContentType.model (or None)."""
        ct: ContentType | None = obj.content_type
        return ct.model if ct else None


class AuditLogDetailSerializer(ScrubJsonKeysMixin, serializers.ModelSerializer):
    """Detail serializer for AuditLog."""

    actor = serializers.SerializerMethodField()
    module_display = serializers.CharField(source="get_module_display", read_only=True)
    content_type_model = serializers.SerializerMethodField()

    # Fields that are JSON payloads coming from snapshots/diffs.
    # We scrub specific keys for better UX/security.
    _json_fields_to_scrub = ("data_before", "data_after", "additional_data")

    class Meta:
        """Meta options."""

        model = AuditLog
        fields = [
            "id",
            "timestamp",
            "actor",
            "action",
            "module",
            "module_display",
            "result",
            "content_type",
            "content_type_model",
            "object_id",
            "source_ip",
            "user_agent",
            "data_before",
            "data_after",
            "additional_data",
        ]

    def get_actor(
        self: "AuditLogDetailSerializer",
        obj: AuditLog,
    ) -> dict[str, Any] | None:
        """Return lightweight actor representation (or None for system actions)."""
        if not obj.actor:
            return None
        return {
            "id": str(obj.actor.id),
            "full_name": obj.actor.full_name,
            "email": obj.actor.email,
        }

    def get_content_type_model(
        self: "AuditLogDetailSerializer",
        obj: AuditLog,
    ) -> str | None:
        """Return ContentType.model (or None)."""
        ct: ContentType | None = obj.content_type
        return ct.model if ct else None
