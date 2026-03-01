"""Views for identity app."""

import hashlib
import logging
import time
from contextlib import suppress
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.contrib.auth import logout as django_logout
from django.core.cache import cache
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.utils.translation import gettext_lazy as _
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView as BaseTokenRefreshView

from identity.adapters import _get_keycloak_refresh_token_from_redis
from identity.models import ProvidersChoices, User
from identity.serializers import (
    CitizenRegistrationSerializer,
    CustomTokenObtainPairSerializer,
    IdentityProviderAccountSerializer,
    LogoutSerializer,
    ResendOTPSerializer,
    SSOLogoutSerializer,
    UserPermissionDetailSerializer,
    VerifyOTPSerializer,
)

logger = logging.getLogger(__name__)

# Cache-based deduplication constants
_REFRESH_CACHE_TIMEOUT = 5  # Seconds to cache a successful refresh result
_REFRESH_LOCK_TIMEOUT = 10  # Seconds before the lock auto-expires (prevents deadlocks)
_REFRESH_POLL_ATTEMPTS = 10  # Number of poll attempts while waiting for another request
_REFRESH_POLL_INTERVAL = 0.1  # Seconds between poll attempts (total wait ≈ 1 second)


class TokenRefreshView(BaseTokenRefreshView):
    """Custom token refresh view with cache-based deduplication.

    Prevents race conditions when multiple frontend requests try to refresh with the
    same token simultaneously.  Uses a cache lock so that only the first request
    performs the actual refresh; concurrent requests wait briefly and receive the
    same new tokens.

    Flow:
        1. Hash the incoming refresh token → deterministic cache keys.
        2. If a cached result already exists → return it immediately.
        3. Try to acquire an atomic lock (``cache.add``).
           - Acquired → perform the refresh, cache the result, release the lock.
           - Not acquired → poll the cache for up to ~1 s, return the cached result
             once available.  If the first request failed, fall through to a normal
             refresh attempt.
    """

    def post(
        self: "TokenRefreshView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Handle token refresh with deduplication for concurrent requests."""
        # Extract the raw refresh token from the request body or cookie
        refresh_token = request.data.get("refresh") or request.COOKIES.get(
            "refresh_token",
        )

        if not refresh_token:
            # No token found – delegate to the parent so it returns the proper
            # validation error (400 – "refresh" field required).
            return super().post(request, *args, **kwargs)

        # Derive deterministic cache keys from the token
        token_hash = hashlib.sha256(refresh_token.encode()).hexdigest()
        cache_key = f"token_refresh:{token_hash}"
        lock_key = f"token_refresh_lock:{token_hash}"

        # Fast path: another request already refreshed this token recently
        cached_result = cache.get(cache_key)
        if cached_result is not None:
            logger.debug(
                "Returning cached refresh result for token hash %s",
                token_hash[:8],
            )
            return Response(cached_result, status=status.HTTP_200_OK)

        # Try to acquire the lock (atomic – only one request can succeed)
        lock_acquired = cache.add(lock_key, True, timeout=_REFRESH_LOCK_TIMEOUT)

        if not lock_acquired:
            # Another request holds the lock – wait for its result
            logger.debug(
                "Refresh in progress for token hash %s, waiting…",
                token_hash[:8],
            )
            for attempt in range(_REFRESH_POLL_ATTEMPTS):
                time.sleep(_REFRESH_POLL_INTERVAL)
                cached_result = cache.get(cache_key)
                if cached_result is not None:
                    logger.debug(
                        "Got cached result after %d poll(s) for token hash %s",
                        attempt + 1,
                        token_hash[:8],
                    )
                    return Response(cached_result, status=status.HTTP_200_OK)

            # Timed out waiting – the first request may have failed; fall through
            # and attempt a normal refresh.
            logger.warning(
                "No cached result after polling for token hash %s, proceeding with refresh",
                token_hash[:8],
            )

        # Perform the actual refresh (only the lock holder normally reaches here)
        try:
            response = super().post(request, *args, **kwargs)

            # Cache a successful result so concurrent requests can pick it up
            if response.status_code == status.HTTP_200_OK:
                cache.set(cache_key, response.data, timeout=_REFRESH_CACHE_TIMEOUT)
                logger.debug(
                    "Cached refresh result for token hash %s",
                    token_hash[:8],
                )

            return response

        except TokenError:
            # The token may have been blacklisted by the first concurrent request
            # that already succeeded – check the cache before giving up.
            cached_result = cache.get(cache_key)
            if cached_result is not None:
                logger.info(
                    "Token refresh failed but found cached result from concurrent "
                    "request for token hash %s",
                    token_hash[:8],
                )
                return Response(cached_result, status=status.HTTP_200_OK)
            raise

        finally:
            # Release the lock (safe even if we never acquired it)
            if lock_acquired:
                cache.delete(lock_key)


def _perform_keycloak_backchannel_logout(refresh_token: str) -> None:
    """Perform Keycloak back-channel logout using refresh token."""
    server_url = getattr(settings, "KEYCLOAK_SERVER_URL", "")
    realm = getattr(settings, "KEYCLOAK_REALM", "")
    if not server_url or not realm:
        return

    keycloak_logout_url = (
        f"{server_url.rstrip('/')}/realms/{realm}/protocol/openid-connect/logout"
    )

    # Get client credentials from settings (SOCIALACCOUNT_PROVIDERS configuration)
    client_id = getattr(settings, "KEYCLOAK_CLIENT_ID", "")
    client_secret = getattr(settings, "KEYCLOAK_CLIENT_SECRET", "")
    if not client_id or not client_secret:
        logger.warning(
            "[KEYCLOAK] sso_logout: Keycloak client credentials not configured",
        )
        return

    try:
        resp = requests.post(
            keycloak_logout_url,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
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
    """Get current user profile with detailed permission information.

    GET /api/v1/auth/profile/
    """
    serializer = UserPermissionDetailSerializer(request.user)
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


class CitizenRegistrationView(APIView):
    """Register a new citizen user.

    Creates a User and IdentityProviderAccount with LOCAL provider
    configured for citizen context only.

    POST /api/v1/auth/register/
    Request body (JSON):
        {
            "email": "citizen@example.com",
            "password": "securepassword123",
            "full_name": "Ahmed Ali",
            "phone_number": "+962791234567",
            "birthdate": "1990-01-01",  # Required, must be at least 18 years old
            "accept_policy": true,  # Required, must accept registration policy
            "captcha_token": "<captcha-token-from-frontend>",  # Required
            "identity_number": "123456789"  # optional
        }

    Returns:
        JSON response indicating registration successful and verification required:
        {
            "message": "Registration successful. Please verify your email using the OTP code sent to you.",
            "requires_verification": true
        }

        Note: User must verify email and then log in to receive JWT tokens.
    """

    permission_classes = [AllowAny]

    def post(self: "CitizenRegistrationView", request: Request) -> Response:
        """Handle citizen registration POST request."""
        serializer = CitizenRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        serializer.save()

        return Response(serializer.data, status=status.HTTP_201_CREATED)


class VerifyRegistrationOTPView(APIView):
    """Verify registration OTP code.

    POST /api/v1/auth/register/verify/
    Request body (JSON):
        {
            "email": "citizen@example.com",
            "code": "123456"
        }

    Returns:
        JSON response with success status. User must log in to get tokens.
    """

    permission_classes = [AllowAny]

    def post(self: "VerifyRegistrationOTPView", request: Request) -> Response:
        """Handle OTP verification POST request."""
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        code = serializer.validated_data["code"]

        try:
            user = User.objects.get(email=email, is_active=True, is_verified=False)
        except User.DoesNotExist:
            return Response(
                {"error": "User not found or already verified."},
                status=status.HTTP_404_NOT_FOUND,
            )

        from identity.services import verify_registration_otp

        is_valid, message = verify_registration_otp(user, code)

        if is_valid and user.is_verified:
            return Response(
                {
                    "success": True,
                    "message": message,
                    "user": {
                        "id": str(user.id),
                        "email": user.email,
                        "full_name": user.full_name,
                        "is_active": user.is_active,
                        "is_verified": user.is_verified,
                    },
                },
                status=status.HTTP_200_OK,
            )

        return Response(
            {"success": is_valid, "message": message},
            status=status.HTTP_200_OK if is_valid else status.HTTP_400_BAD_REQUEST,
        )


class ResendRegistrationOTPView(APIView):
    """Resend registration OTP code.

    POST /api/v1/auth/register/resend-otp/
    Request body (JSON):
        {
            "email": "citizen@example.com"
        }

    Returns:
        JSON response with success status.
    """

    permission_classes = [AllowAny]

    def post(self: "ResendRegistrationOTPView", request: Request) -> Response:
        """Handle resend OTP POST request."""
        serializer = ResendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]

        try:
            user = User.objects.get(email=email, is_active=True, is_verified=False)
        except User.DoesNotExist:
            return Response(
                {"error": "User not found or already verified."},
                status=status.HTTP_404_NOT_FOUND,
            )

        from identity.services import has_valid_registration_otp, send_registration_otp

        # Check if there's already a valid OTP
        if has_valid_registration_otp(user):
            return Response(
                {
                    "success": False,
                    "message": (
                        "A valid OTP code has already been sent. "
                        "Please check your email or wait for it to expire before requesting a new one."
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        sent = send_registration_otp(user)

        return Response(
            {
                "success": sent,
                "message": (
                    "OTP sent successfully to your email."
                    if sent
                    else "Failed to send OTP. Please try again later."
                ),
            },
        )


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

    def post(self: "KeycloakLogoutView", request: Request) -> Response:
        """Handle logout request."""
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        refresh_token = serializer.validated_data["refresh_token"]

        # Blacklist refresh token
        with suppress(Exception):
            RefreshToken(refresh_token).blacklist()

        return Response(
            {"success": True, "message": _("Logged out successfully")},
        )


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

    def post(self: "KeycloakSSOLogoutView", request: Request) -> Response:
        """Handle SSO logout request."""
        serializer = SSOLogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        jwt_refresh_token = serializer.validated_data["refresh_token"]

        # Get Keycloak refresh token from Redis (using user_id as key)
        # We store it in Redis during login with 7-day TTL
        try:

            keycloak_refresh_token = _get_keycloak_refresh_token_from_redis(
                user_id=str(request.user.id),
            )

            if not keycloak_refresh_token:
                logger.warning(
                    "[KEYCLOAK] sso_logout: refresh token not found in Redis for user_id=%s",
                    request.user.id,
                )

        except Exception as e:
            logger.warning(
                "[KEYCLOAK] sso_logout: error retrieving refresh token from Redis: %s",
                str(e),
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
            {
                "success": True,
                "message": _("Logged out successfully from Keycloak"),
            },
        )
