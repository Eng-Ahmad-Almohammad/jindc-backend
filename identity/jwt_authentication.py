"""JWT authentication helpers for cookie-based auth."""

from __future__ import annotations

from typing import Optional

from django.http import HttpRequest
from rest_framework_simplejwt.authentication import JWTAuthentication


class CookieJWTAuthentication(JWTAuthentication):
    """JWTAuthentication that also supports reading the access token from cookies.

    - Keeps full support for standard Authorization header:
      Authorization: Bearer <token>
    - Adds fallback for OAuth/cookie-based flows:
      Cookie: access_token=<token>
    """

    access_cookie_name = "access_token"

    def get_header(
        self: "CookieJWTAuthentication",
        request: HttpRequest,
    ) -> Optional[bytes]:
        """Return an auth header-like bytes value, falling back to cookie token."""
        header = super().get_header(request)
        if header:
            return header

        cookie_token = request.COOKIES.get(self.access_cookie_name)
        if not cookie_token:
            return None

        # JWTAuthentication expects a bytes header in the same format as HTTP_AUTHORIZATION.
        return f"Bearer {cookie_token}".encode("utf-8")
