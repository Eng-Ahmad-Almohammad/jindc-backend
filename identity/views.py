"""Views for identity app."""

import logging
from contextlib import suppress
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.contrib.auth import logout as django_logout
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken
from rest_framework_simplejwt.tokens import RefreshToken

from identity.models import ProvidersChoices
from identity.serializers import (
    CustomTokenObtainPairSerializer,
    IdentityProviderAccountSerializer,
    LogoutSerializer,
    SSOLogoutSerializer,
    UserSerializer,
)

logger = logging.getLogger(__name__)


def _perform_keycloak_backchannel_logout(refresh_token: str) -> None:
    """Perform Keycloak back-channel logout using refresh token."""
    server_url = getattr(settings, "KEYCLOAK_SERVER_URL", "")
    realm = getattr(settings, "KEYCLOAK_REALM", "")
    if not server_url or not realm:
        return

    keycloak_logout_url = (
        f"{server_url.rstrip('/')}/realms/{realm}/protocol/openid-connect/logout"
    )

    try:
        from allauth.socialaccount.models import SocialApp

        socialapp = SocialApp.objects.filter(
            provider="openid_connect",
            provider_id="keycloak",
        ).first()
        if not socialapp or not socialapp.client_id or not socialapp.secret:
            logger.warning("[KEYCLOAK] sso_logout: SocialApp not configured")
            return

        resp = requests.post(
            keycloak_logout_url,
            data={
                "client_id": socialapp.client_id,
                "client_secret": socialapp.secret,
                "refresh_token": refresh_token,
            },
            timeout=5,
        )
        if getattr(settings, "KEYCLOAK_DEBUG", False):
            body_preview = (resp.text or "")[:200]
            logger.info(
                "[KEYCLOAK] sso_logout: backchannel status=%s content_type=%s body_preview=%r",
                resp.status_code,
                resp.headers.get("content-type"),
                body_preview,
            )
    except Exception as e:
        logger.warning(
            "[KEYCLOAK] sso_logout: backchannel logout failed: %s",
            str(e),
        )


def _get_keycloak_refresh_token_from_storage(request: HttpRequest) -> str | None:
    """Get Keycloak refresh token from database or session (for use during login).

    Does NOT try JWT token (used when creating new JWT).
    Returns None if not found.
    """
    # Try database (SocialToken) - avoids session cookie issues
    if request.user.is_authenticated:
        try:
            from allauth.socialaccount.models import SocialToken

            social_token = SocialToken.objects.filter(
                account__user=request.user,
                account__provider="openid_connect",
            ).first()
            if (
                social_token
                and hasattr(social_token, "token_secret")
                and social_token.token_secret
            ):
                return social_token.token_secret
        except Exception as e:
            logger.warning(
                "[KEYCLOAK] could not retrieve refresh_token from SocialToken: %s",
                str(e),
            )

    # Fallback to session (for backward compatibility)
    return request.session.get("keycloak_refresh_token")


def _get_keycloak_refresh_token_from_jwt(request: HttpRequest) -> str | None:
    """Get Keycloak refresh token from JWT token (preferred method).

    Returns None if not found or if token is invalid.
    """
    try:
        from identity.jwt_authentication import CookieJWTAuthentication

        jwt_auth = CookieJWTAuthentication()
        raw_token = jwt_auth.get_raw_token(jwt_auth.get_header(request))
        if raw_token:
            validated_token = jwt_auth.get_validated_token(raw_token)
            return validated_token.get("keycloak_refresh_token")
    except Exception:
        # Token is invalid or missing - this is OK
        pass
    return None


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def user_profile(request: Request) -> Response:
    """Get current user profile.

    GET /api/v1/auth/profile/
    """
    serializer = UserSerializer(request.user)
    return Response(serializer.data, status=status.HTTP_200_OK)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def user_identities(request: Request) -> Response:
    """Get current user's identity accounts.

    GET /api/v1/auth/identities/
    """
    identities = request.user.identity_accounts.filter(is_active=True)
    serializer = IdentityProviderAccountSerializer(identities, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)


def keycloak_oauth_callback(request: HttpRequest) -> HttpResponse:
    """Generate our JWT tokens after django-allauth Keycloak login.

    This endpoint is meant to be the `LOGIN_REDIRECT_URL` for the allauth flow.
    It assumes `request.user` is authenticated via Django session after the
    Keycloak social login completed.
    """
    if not request.user.is_authenticated:
        logger.warning("Keycloak callback: user not authenticated after social login.")
        if settings.FRONTEND_AUTH_ERROR_URL:
            return redirect(
                f"{settings.FRONTEND_AUTH_ERROR_URL}?reason=not_authenticated",
            )
        return redirect(settings.FRONTEND_URL or "/")

    identity_account = request.user.identity_accounts.filter(
        provider=ProvidersChoices.KEYCLOAK,
        is_active=True,
    ).first()

    if not identity_account:
        logger.error(
            "Keycloak callback: no active KEYCLOAK IdentityProviderAccount for user=%s",
            request.user.id,
        )
        if settings.FRONTEND_AUTH_ERROR_URL:
            return redirect(f"{settings.FRONTEND_AUTH_ERROR_URL}?reason=no_identity")
        return redirect(settings.FRONTEND_URL or "/")

    if getattr(settings, "KEYCLOAK_DEBUG", False):
        logger.info(
            "[KEYCLOAK] callback: user_id=%s identity_id=%s provider=%s",
            request.user.id,
            identity_account.id,
            identity_account.provider,
        )

    # Attach identity so our serializer injects `access_context` + `identity_id`.
    request.user._identity_account = (
        identity_account  # noqa: SLF001 (intentional runtime attachment)
    )

    # Get Keycloak refresh token and attach to user for JWT inclusion
    # Use storage (database/session) since we're creating a new JWT
    keycloak_refresh_token = _get_keycloak_refresh_token_from_storage(request)
    if keycloak_refresh_token:
        request.user._keycloak_refresh_token = keycloak_refresh_token  # noqa: SLF001

    refresh_token = CustomTokenObtainPairSerializer.get_token(request.user)
    access_token = refresh_token.access_token

    # Redirect to frontend with tokens in URL query parameters
    # Frontend will read tokens from URL and set cookies (same-origin, no cross-origin issues)
    frontend_url = settings.FRONTEND_AUTH_SUCCESS_URL or settings.FRONTEND_URL or "/"

    # Build URL with tokens as query parameters
    token_params = {
        "access_token": str(access_token),
        "refresh_token": str(refresh_token),
    }

    # Check if frontend_url already has query parameters
    separator = "&" if "?" in frontend_url else "?"
    redirect_url = f"{frontend_url}{separator}{urlencode(token_params)}"

    if getattr(settings, "KEYCLOAK_DEBUG", False):
        logger.info(
            "[KEYCLOAK] callback: redirecting to frontend with tokens in URL (user_id=%s)",
            request.user.id,
        )

    return redirect(redirect_url)


class KeycloakLogoutView(APIView):
    """Logout from our app (local logout).

    Notes:
    - This blacklists the JWT refresh token.
    - The JWT refresh token MUST be provided in the POST request body as `refresh_token`.
      Frontend should extract it from cookies and send it explicitly.

    POST /api/v1/auth/keycloak/logout/
    Request body (JSON):
        {
            "refresh_token": "jwt_refresh_token_here"
        }

    Returns:
        JSON response with success status.
    """

    def post(self: "KeycloakLogoutView", request: Request) -> Response:
        """Handle logout request."""
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        refresh_token = serializer.validated_data["refresh_token"]

        # Blacklist refresh token
        with suppress(Exception):
            RefreshToken(refresh_token).blacklist()

        return Response({"success": True, "message": "Logged out successfully"})


class KeycloakSSOLogoutView(APIView):
    """Logout from our app + Keycloak using back-channel logout (refresh_token).

    Notes:
    - This clears Django session.
    - Then it POSTs to Keycloak's logout endpoint (refresh-token based), which
      does NOT require `id_token_hint`.
    - The JWT refresh token MUST be provided in the POST request body as `refresh_token`.
      The backend will extract the `keycloak_refresh_token` claim from the JWT and use it
      for Keycloak back-channel logout.

    POST /api/v1/auth/keycloak/sso-logout/
    Request body (JSON):
        {
            "refresh_token": "jwt_refresh_token_here"
        }

    Returns:
        JSON response with success status.
    """

    def post(self: "KeycloakSSOLogoutView", request: Request) -> Response:
        """Handle SSO logout request."""
        serializer = SSOLogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        jwt_refresh_token = serializer.validated_data["refresh_token"]

        # Extract Keycloak refresh token from JWT refresh token claims
        try:
            refresh_token_obj = RefreshToken(jwt_refresh_token)
            keycloak_refresh_token = refresh_token_obj.get("keycloak_refresh_token")
        except (InvalidToken, TypeError, AttributeError) as e:
            logger.warning(
                "[KEYCLOAK] sso_logout: could not extract keycloak_refresh_token from JWT: %s",
                str(e),
            )
            return Response(
                {
                    "error": "Invalid refresh token or missing keycloak_refresh_token claim",
                },
                status=400,
            )

        if not keycloak_refresh_token:
            logger.warning(
                "[KEYCLOAK] sso_logout: keycloak_refresh_token not found in JWT claims",
            )
            return Response(
                {"error": "keycloak_refresh_token not found in refresh token"},
                status=400,
            )

        # Perform Keycloak back-channel logout
        if getattr(settings, "KEYCLOAK_DEBUG", False):
            logger.info(
                "[KEYCLOAK] sso_logout: keycloak_refresh_token_extracted=%s",
                bool(keycloak_refresh_token),
            )

        _perform_keycloak_backchannel_logout(keycloak_refresh_token)

        # Clear local auth state + session tokens
        request.session.pop("keycloak_refresh_token", None)
        django_logout(request)

        return Response(
            {"success": True, "message": "Logged out successfully from Keycloak"},
        )
