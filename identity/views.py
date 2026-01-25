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

    permission_classes = [IsAuthenticated]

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
    - Requires authentication (user must be logged in).
    - Then it POSTs to Keycloak's logout endpoint (refresh-token based), which
      does NOT require `id_token_hint`.
    - Retrieves the Keycloak refresh token from the database (SocialToken) for back-channel logout.

    POST /api/v1/auth/keycloak/sso-logout/
    Request body (JSON):
        {
            "refresh_token": "jwt_refresh_token_here"
        }

    Returns:
        JSON response with success status.
    """

    permission_classes = [IsAuthenticated]

    def post(self: "KeycloakSSOLogoutView", request: Request) -> Response:
        """Handle SSO logout request."""
        serializer = SSOLogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        jwt_refresh_token = serializer.validated_data["refresh_token"]

        # Get Keycloak refresh token from database (SocialToken)
        # We store it in the database during login, so we retrieve it here
        try:
            from allauth.socialaccount.models import SocialToken

            # Get SocialToken for the authenticated user
            social_token = SocialToken.objects.filter(
                account__user=request.user,
            ).first()

            if not social_token or not social_token.token:
                logger.warning(
                    "[KEYCLOAK] sso_logout: SocialToken not found for user_id=%s",
                    request.user.id,
                )
                return Response(
                    {"error": "Keycloak refresh token not found in database"},
                    status=400,
                )

            keycloak_refresh_token = social_token.token

        except Exception as e:
            logger.warning(
                "[KEYCLOAK] sso_logout: error retrieving refresh token from database: %s",
                str(e),
            )
            return Response(
                {"error": "Failed to retrieve Keycloak refresh token"},
                status=500,
            )

        # Perform Keycloak back-channel logout
        if getattr(settings, "KEYCLOAK_DEBUG", False):
            logger.info(
                "[KEYCLOAK] sso_logout: keycloak_refresh_token_retrieved=%s",
                bool(keycloak_refresh_token),
            )

        _perform_keycloak_backchannel_logout(keycloak_refresh_token)
        with suppress(Exception):
            RefreshToken(jwt_refresh_token).blacklist()
        # Clear local auth state
        django_logout(request)

        return Response(
            {"success": True, "message": "Logged out successfully from Keycloak"},
        )
