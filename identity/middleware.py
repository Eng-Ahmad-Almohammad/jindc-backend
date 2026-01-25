"""Middleware for identity app."""

import logging
from typing import Callable

from django.http import HttpRequest, HttpResponse
from rest_framework_simplejwt.exceptions import InvalidToken

from identity.jwt_authentication import CookieJWTAuthentication

logger = logging.getLogger(__name__)


class AccessContextMiddleware:
    """Middleware to extract and attach access_context from JWT token.

    Adds request.access_context attribute based on the JWT token claims.
    This allows views to check which context (CITIZEN/EMPLOYEE) the user is operating in.
    """

    def __init__(
        self: "AccessContextMiddleware",
        get_response: Callable[[HttpRequest], HttpResponse],
    ) -> None:
        """Initialize middleware."""
        self.get_response = get_response
        self.jwt_authenticator = CookieJWTAuthentication()

    def __call__(self: "AccessContextMiddleware", request: HttpRequest) -> HttpResponse:
        """Process request and attach access_context."""
        # Initialize access_context as None
        request.access_context = None
        request.identity_id = None

        # Only process API requests (skip admin, static files, etc.)
        if not request.path.startswith("/api/"):
            return self.get_response(request)

        # Try to authenticate and extract token
        try:
            validated_token = self.jwt_authenticator.get_validated_token(
                self.jwt_authenticator.get_raw_token(
                    self.jwt_authenticator.get_header(request),
                ),
            )
            user = self.jwt_authenticator.get_user(validated_token)

            # Extract custom claims
            request.access_context = validated_token.get("access_context")
            request.identity_id = validated_token.get("identity_id")

            # Attach user to request (JWT authenticator does this, but ensure it's set)
            if not hasattr(request, "user") or not request.user.is_authenticated:
                request.user = user

            logger.debug(
                "Access context extracted: %s for user %s",
                request.access_context,
                user.id,
            )

        except (InvalidToken, AttributeError, TypeError) as e:
            # Token is invalid or missing - this is OK for unauthenticated requests
            logger.debug("No valid JWT token found: %s", str(e))
        except Exception as e:
            # Log unexpected errors but don't break the request
            logger.warning("Error extracting access context: %s", str(e))

        return self.get_response(request)
