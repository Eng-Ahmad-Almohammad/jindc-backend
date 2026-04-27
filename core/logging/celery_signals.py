"""Celery signals that propagate correlation IDs into the logging context.

Import this module once from ``core/celery.py`` to wire up the signals.
Each Celery task then automatically inherits a ``request_id`` equal to its
``task_id`` so logs emitted inside a task body can be correlated in Loki
with the same ``{request_id="<task_id>"}`` selector used for HTTP requests.

If the HTTP caller passes ``request_id`` in the task ``headers`` dict (e.g.
via ``apply_async(headers={"request_id": request.request_id})``), that value
is used instead of the task_id, preserving end-to-end traceability from the
originating HTTP request through asynchronous processing.
"""

import logging

from celery import signals

from core.logging.filters import set_request_id, set_user_id

logger = logging.getLogger(__name__)


@signals.task_prerun.connect
def _task_prerun(
    *,
    task_id: str | None = None,
    task: object = None,
    **kwargs: object,
) -> None:
    """Set logging context before the task body runs."""
    # Prefer any request_id threaded through from the HTTP layer.
    inbound_id: str | None = None
    request = getattr(task, "request", None)
    if request is not None:
        inbound_id = (getattr(request, "headers", None) or {}).get("request_id")

    correlation_id = inbound_id or task_id or "unknown"
    set_request_id(correlation_id)

    logger.info(
        "Task started",
        extra={
            "event": "celery.task.started",
            "task_name": getattr(task, "name", None),
            "task_id": task_id,
        },
    )


@signals.task_postrun.connect
def _task_postrun(
    *,
    task_id: str | None = None,
    task: object = None,
    state: str | None = None,
    **kwargs: object,
) -> None:
    """Log task completion and clear the logging context."""
    logger.info(
        "Task completed",
        extra={
            "event": "celery.task.completed",
            "task_name": getattr(task, "name", None),
            "task_id": task_id,
            "task_state": state,
        },
    )
    set_request_id(None)
    set_user_id(None)


@signals.task_failure.connect
def _task_failure(
    *,
    task_id: str | None = None,
    exception: BaseException | None = None,
    sender: object = None,
    **kwargs: object,
) -> None:
    """Log unhandled task failures."""
    logger.error(
        "Task failed: %s",
        str(exception),
        exc_info=True,
        extra={
            "event": "celery.task.failed",
            "task_name": getattr(sender, "name", None),
            "task_id": task_id,
        },
    )


@signals.task_retry.connect
def _task_retry(
    *,
    task_id: str | None = None,
    reason: object = None,
    sender: object = None,
    **kwargs: object,
) -> None:
    """Log task retry attempts."""
    logger.warning(
        "Task retry scheduled: %s",
        str(reason),
        extra={
            "event": "celery.task.retry",
            "task_name": getattr(sender, "name", None),
            "task_id": task_id,
        },
    )
