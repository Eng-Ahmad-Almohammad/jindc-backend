"""Request logging and correlation-ID middleware."""

import logging
import time
import uuid
from typing import Callable

from django.http import HttpRequest, HttpResponse

from core.logging.filters import set_request_id, set_user_id

logger = logging.getLogger(__name__)

# The header name used both to accept an inbound ID and to echo it back.
REQUEST_ID_HEADER = "X-Request-ID"


class CorrelationIdMiddleware:
    """Generate or propagate a request-scoped correlation ID.

    Place this as the **first** entry in ``MIDDLEWARE`` so that every
    subsequent middleware and view benefits from a populated ``request_id``
    in the logging context.

    Reads (in order of preference):
      1. ``X-Request-ID`` request header (set by API gateway / load balancer)
      2. ``X-Correlation-ID`` request header (alternative convention)
      3. A freshly generated UUIDv4

    The resolved ID is:
      * Stored in ``request.request_id``
      * Written to the ``request_id`` contextvar so ``RequestContextFilter``
        can inject it into every log record automatically
      * Echoed back in the ``X-Request-ID`` response header
    """

    def __init__(
        self: "CorrelationIdMiddleware",
        get_response: Callable[[HttpRequest], HttpResponse],
    ) -> None:
        """Store the next middleware/view callable."""
        self.get_response = get_response

    def __call__(self: "CorrelationIdMiddleware", request: HttpRequest) -> HttpResponse:
        """Assign a correlation ID and propagate it through the request."""
        request_id = (
            request.META.get("HTTP_X_REQUEST_ID")
            or request.META.get("HTTP_X_CORRELATION_ID")
            or str(uuid.uuid4())
        )
        request.request_id = request_id
        set_request_id(request_id)

        response = self.get_response(request)

        response[REQUEST_ID_HEADER] = request_id

        # Clear context so it does not bleed into subsequent requests on the
        # same thread (relevant for gunicorn sync workers that reuse threads).
        set_request_id(None)
        set_user_id(None)

        return response


class RequestLoggingMiddleware:
    """Log every HTTP request with timing, status code, and user context.

    Place this middleware **after** authentication middleware
    (``identity.middleware.AccessContextMiddleware``) so that ``request.user``
    and ``request.identity_id`` are already populated when this middleware
    runs.  It then updates the ``user_id`` contextvar for the duration of the
    request so that all downstream log calls include the authenticated user.

    Emits two structured log events per request:

    * ``http.request.started``  — immediately before the view is called
    * ``http.request.completed`` — after the response is produced, with
      ``status_code`` and ``duration_ms``

    Log level is chosen automatically:
      * 5xx responses → ERROR
      * 4xx responses → WARNING
      * everything else → INFO
    """

    def __init__(
        self: "RequestLoggingMiddleware",
        get_response: Callable[[HttpRequest], HttpResponse],
    ) -> None:
        """Store the next middleware/view callable."""
        self.get_response = get_response

    def __call__(
        self: "RequestLoggingMiddleware",
        request: HttpRequest,
    ) -> HttpResponse:
        """Log request start/completion with timing and user context."""
        # Capture user_id now that authentication has already run.
        user = getattr(request, "user", None)
        identity_id = getattr(request, "identity_id", None)

        if identity_id:
            set_user_id(str(identity_id))
        elif user and getattr(user, "is_authenticated", False):
            set_user_id(str(user.pk))

        logger.info(
            "Request started",
            extra={
                "event": "http.request.started",
                "method": request.method,
                "path": request.path,
            },
        )

        start = time.monotonic()
        response = self.get_response(request)
        duration_ms = round((time.monotonic() - start) * 1000)

        status = response.status_code
        log_level = (
            logging.ERROR
            if status >= 500
            else (logging.WARNING if status >= 400 else logging.INFO)
        )

        logger.log(
            log_level,
            "Request completed",
            extra={
                "event": "http.request.completed",
                "method": request.method,
                "path": request.path,
                "status_code": status,
                "duration_ms": duration_ms,
            },
        )

        return response
