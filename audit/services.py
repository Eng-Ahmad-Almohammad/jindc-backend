"""Centralized audit logging service."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from django.contrib.contenttypes.models import ContentType

from audit.models import AuditLog
from audit.utils import get_client_ip

if TYPE_CHECKING:
    from django.db import models
    from rest_framework.request import Request

    from identity.models import User

logger = logging.getLogger(__name__)


def log(
    *,
    actor: User | None = None,
    action: str,
    module: str,
    request: Request | None = None,
    result: str = "success",
    content_object: models.Model | None = None,
    data_before: dict[str, Any] | None = None,
    data_after: dict[str, Any] | None = None,
    additional_data: dict[str, Any] | None = None,
) -> AuditLog | None:
    """Write a single audit-trail entry.

    All parameters are keyword-only so call-sites are self-documenting.
    The entire body is wrapped in try/except so audit logging never
    interrupts the calling code path.
    """
    try:
        source_ip = get_client_ip(request)
        user_agent = ""
        if request is not None:
            meta = getattr(request, "META", None)
            if meta:
                user_agent = meta.get("HTTP_USER_AGENT", "")

        ct = None
        obj_id = ""
        if content_object is not None:
            ct = ContentType.objects.get_for_model(content_object)
            obj_id = str(content_object.pk)

        return AuditLog.objects.create(
            actor=actor,
            action=action,
            module=module,
            source_ip=source_ip,
            user_agent=user_agent,
            result=result,
            content_type=ct,
            object_id=obj_id,
            data_before=data_before or {},
            data_after=data_after or {},
            additional_data=additional_data or {},
        )
    except Exception:
        logger.exception(
            "Failed to write audit log entry",
            extra={
                "event": "audit.log.write.failed",
                "module": module,
                "action": action,
                "result": result,
                "has_actor": actor is not None,
                "has_content_object": content_object is not None,
            },
        )
        return None
