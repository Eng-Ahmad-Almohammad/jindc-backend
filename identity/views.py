"""Views for identity app."""

import logging
from contextlib import suppress

import requests
from allauth.socialaccount.models import SocialApp
from django.conf import settings
from django.contrib.auth import logout as django_logout
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.http import require_GET
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from identity.models import ProvidersChoices
from identity.serializers import CustomTokenObtainPairSerializer, IdentityProviderAccountSerializer, UserSerializer

logger = logging.getLogger(__name__)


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

    response = redirect(
        settings.FRONTEND_AUTH_SUCCESS_URL or settings.FRONTEND_URL or "/",
    )

    secure_cookie = bool(getattr(settings, "SESSION_COOKIE_SECURE", False))
    samesite = getattr(settings, "SESSION_COOKIE_SAMESITE", "Lax")
    cookie_domain = getattr(settings, "SESSION_COOKIE_DOMAIN", None) or None

    response.set_cookie(
        "access_token",
        str(access_token),
        httponly=True,
        secure=secure_cookie,
        samesite=samesite,
        max_age=60 * 60,  # 1 hour
        path="/",
        domain=cookie_domain,
    )
    response.set_cookie(
        "refresh_token",
        str(refresh_token),
        httponly=True,
        secure=secure_cookie,
        samesite=samesite,
        max_age=60 * 60 * 24 * 7,  # 7 days
        path="/",
        domain=cookie_domain,
    )

    if getattr(settings, "KEYCLOAK_DEBUG", False):
        logger.info(
            "[KEYCLOAK] callback: jwt_cookies_set secure=%s samesite=%s domain=%s",
            secure_cookie,
            samesite,
            cookie_domain,
        )

    return response


def keycloak_logout(request: HttpRequest) -> HttpResponse:
    """Clear JWT cookies issued by the Keycloak callback."""
    response = redirect(settings.FRONTEND_URL or "/")
    cookie_domain = getattr(settings, "SESSION_COOKIE_DOMAIN", None) or None
    response.delete_cookie("access_token", path="/", domain=cookie_domain)
    response.delete_cookie("refresh_token", path="/", domain=cookie_domain)
    with suppress(Exception):
        simple_jwt_refresh_token = request.COOKIES.get("refresh_token")
        RefreshToken(simple_jwt_refresh_token).blacklist()
    return response


@require_GET
def keycloak_sso_logout(request: HttpRequest) -> HttpResponse:
    """Logout from our app + Keycloak using back-channel logout (refresh_token).

    Notes:
    - This clears our JWT cookies and Django session.
    - Then it POSTs to Keycloak's logout endpoint (refresh-token based), which
      does NOT require `id_token_hint`.
    """
    next_url = request.GET.get("next") or getattr(settings, "FRONTEND_URL", "") or "/"
    cookie_domain = getattr(settings, "SESSION_COOKIE_DOMAIN", None) or None
    # Build Keycloak logout URL
    server_url = getattr(settings, "KEYCLOAK_SERVER_URL", "")
    realm = getattr(settings, "KEYCLOAK_REALM", "")
    keycloak_logout_url = None
    if server_url and realm:
        keycloak_logout_url = (
            f"{server_url.rstrip('/')}/realms/{realm}/protocol/openid-connect/logout"
        )

    # Try Keycloak back-channel logout if we have refresh_token + client secret
    refresh_token = request.session.get("keycloak_refresh_token")
    if getattr(settings, "KEYCLOAK_DEBUG", False):
        logger.info(
            "[KEYCLOAK] sso_logout: session_refresh_token_present=%s",
            bool(refresh_token),
        )
    if keycloak_logout_url and refresh_token:
        try:
            socialapp = (
                SocialApp.objects.on_site(request)
                .filter(provider="openid_connect", provider_id="keycloak")
                .first()
            )
            if socialapp and socialapp.client_id and socialapp.secret:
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
                    # Keycloak often returns 204 No Content for this endpoint.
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

    # Clear local auth state + session tokens
    request.session.pop("keycloak_refresh_token", None)
    django_logout(request)

    # Redirect back to frontend and clear JWT cookies
    response = redirect(next_url)
    response.delete_cookie("access_token", path="/", domain=cookie_domain)
    response.delete_cookie("refresh_token", path="/", domain=cookie_domain)
    with suppress(Exception):
        simple_jwt_refresh_token = request.COOKIES.get("refresh_token")
        RefreshToken(simple_jwt_refresh_token).blacklist()
    return response
