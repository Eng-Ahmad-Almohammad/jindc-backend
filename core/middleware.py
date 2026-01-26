"""API Response Wrapper Middleware."""

import json
from typing import Any

from django.http import HttpRequest, HttpResponse, JsonResponse


class APIResponseWrapperMiddleware:
    """API Response Wrapper Middleware.

    Wrap ALL API responses into:
    {
        "success": true | false,
        "data": ...,
        "error": { type, message, details }
    }
    """

    def __init__(
        self: "APIResponseWrapperMiddleware",
        get_response: Any,  # noqa: ANN401
    ) -> None:
        """Initialize the middleware."""
        self.get_response = get_response

    def __call__(
        self: "APIResponseWrapperMiddleware",
        request: HttpRequest,
    ) -> HttpResponse:
        """Call the middleware."""
        # Skip allauth OAuth callback URLs (they return redirects, not JSON)
        if request.path.startswith("/api/v1/auth/accounts/"):
            return self.get_response(request)

        response = self.get_response(request)

        # Skip non-JSON responses
        if "application/json" not in response.get("content-type", ""):
            return response

        try:
            data = json.loads(response.content.decode())
        except Exception:
            return response

        status = response.status_code

        # ---- SUCCESS ----
        if 200 <= status < 300:
            wrapped = {
                "success": True,
                "data": data,
            }
            return JsonResponse(
                wrapped,
                status=status,
            )
        # ---- ERROR ----
        wrapped = {
            "success": False,
            "error": data,
        }

        return JsonResponse(wrapped, status=status)

    def _detect_error_type(
        self: "APIResponseWrapperMiddleware",
        status: int,
    ) -> str:
        """Detect error type."""
        if status == 400:
            return "validation_error"
        if status in (401, 403):
            return "auth_error"
        if status == 429:
            return "rate_limit"
        return "server_error"
