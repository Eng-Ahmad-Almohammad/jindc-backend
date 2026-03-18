"""Serializers for the audit app read API."""

from __future__ import annotations

from typing import Any

from django.contrib.contenttypes.models import ContentType
from rest_framework import serializers

from audit.models import AuditLog


class AuditLogActorSerializer(serializers.Serializer):
    """Lightweight actor representation for audit log responses."""

    id = serializers.CharField()
    full_name = serializers.CharField()
    email = serializers.EmailField(allow_null=True)


class AuditLogListSerializer(serializers.ModelSerializer):
    """List serializer for AuditLog."""

    actor = serializers.SerializerMethodField()
    module_display = serializers.CharField(source="get_module_display", read_only=True)
    content_type_model = serializers.SerializerMethodField()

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


class AuditLogDetailSerializer(serializers.ModelSerializer):
    """Detail serializer for AuditLog."""

    actor = serializers.SerializerMethodField()
    module_display = serializers.CharField(source="get_module_display", read_only=True)
    content_type_model = serializers.SerializerMethodField()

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
