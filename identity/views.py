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
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import (
    TokenObtainPairView as BaseTokenObtainPairView,
    TokenRefreshView as BaseTokenRefreshView,
)
from simple_history.models import HistoricalRecords

from audit.models import AuditModuleChoices
from audit.services import log as audit_log
from identity.adapters import _get_keycloak_refresh_token_from_redis
from identity.models import IdentityProviderAccount, ProvidersChoices, User
from identity.serializers import (
    ChangePasswordSerializer,
    CitizenRegistrationSerializer,
    CustomTokenObtainPairSerializer,
    DeleteAccountSerializer,
    IdentityProviderAccountSerializer,
    LogoutSerializer,
    ResendOTPSerializer,
    ResetPasswordSerializer,
    SSOLogoutSerializer,
    UpdatePhoneNumberSerializer,
    UserPermissionDetailSerializer,
    UserSerializer,
    VerifyOTPSerializer,
)

logger = logging.getLogger(__name__)

# Cache-based deduplication constants
_REFRESH_CACHE_TIMEOUT = 5  # Seconds to cache a successful refresh result
_REFRESH_LOCK_TIMEOUT = 10  # Seconds before the lock auto-expires (prevents deadlocks)
_REFRESH_POLL_ATTEMPTS = 10  # Number of poll attempts while waiting for another request
_REFRESH_POLL_INTERVAL = 0.1  # Seconds between poll attempts (total wait ≈ 1 second)

# Login brute-force protection
_LOGIN_MAX_FAILED_ATTEMPTS = 5
_LOGIN_LOCKOUT_SECONDS = 15 * 60


class TokenObtainPairView(BaseTokenObtainPairView):
    """JWT login endpoint with temporary lockout on repeated failures."""

    def _check_lockout(
        self: "TokenObtainPairView",
        lockout_key: str,
    ) -> Response | None:
        """Check if user is currently locked out.

        Args:
            lockout_key: Cache key for lockout status

        Returns:
            Response with 429 status if locked out, None otherwise
        """
        locked_until = cache.get(lockout_key)
        is_locked_out = locked_until and locked_until > time.time()
        if is_locked_out:
            retry_after = max(1, int(locked_until - time.time()))
            logger.warning(
                "Login blocked due to lockout",
                extra={
                    "event": "identity.login.blocked.lockout",
                    "retry_after_seconds": retry_after,
                    "lockout_key": lockout_key,
                },
            )
            return Response(
                {
                    "errors": [
                        {
                            "detail": _(
                                "Too many failed login attempts. Please try again later. "
                                "Retry after %(seconds)s seconds.",
                            )
                            % {"seconds": retry_after},
                            "code": "login_temporarily_blocked",
                            "retry_after_seconds": retry_after,
                        },
                    ],
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        return None

    def _authenticate_user(
        self: "TokenObtainPairView",
        request: Request,
        username: str,
        password: str,
    ) -> User | None:
        """Authenticate user with fallback for unverified users.

        Args:
            request: HTTP request
            username: Username/email
            password: Password (may be encrypted)

        Returns:
            Authenticated User or None
        """
        from django.contrib.auth import authenticate

        from identity.utils.encryption import RSAEncryption

        decrypted_password = RSAEncryption.decrypt_if_encrypted(password)
        authenticated_user = authenticate(
            request=request._request if hasattr(request, "_request") else request,
            username=username,
            password=decrypted_password,
        )

        # If authentication failed, check if it's because user is unverified
        # Allow unverified users to proceed with OTP verification
        if not authenticated_user:
            try:
                user = User.objects.get(email__iexact=username, is_active=True)
                if user.check_password(decrypted_password):
                    local_identity = IdentityProviderAccount.objects.filter(
                        user=user,
                        provider=ProvidersChoices.LOCAL,
                        is_active=True,
                    ).first()
                    if local_identity:
                        authenticated_user = user
            except User.DoesNotExist:
                pass

        return authenticated_user

    def _handle_successful_authentication(
        self: "TokenObtainPairView",
        authenticated_user: User,
        failures_key: str,
        lockout_key: str,
    ) -> Response:
        """Handle successful authentication by sending OTP.

        Args:
            authenticated_user: Authenticated user
            failures_key: Cache key for failure count
            lockout_key: Cache key for lockout status

        Returns:
            Response with OTP status
        """
        local_identity = IdentityProviderAccount.objects.filter(
            user=authenticated_user,
            provider=ProvidersChoices.LOCAL,
            is_active=True,
        ).first()

        if not local_identity:
            logger.warning(
                "User %s authenticated but does not have LOCAL identity account. "
                "Email/password login requires LOCAL provider.",
                authenticated_user.email,
                extra={
                    "event": "identity.login.failed.missing_local_identity",
                    "user_id": str(authenticated_user.id),
                },
            )
            return Response(
                {
                    "errors": [
                        {
                            "detail": _("Invalid email or password."),
                            "code": "invalid_email_or_password",
                        },
                    ],
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Reset lockout on successful authentication
        cache.delete(failures_key)
        cache.delete(lockout_key)

        from identity.services import send_login_otp

        otp_sent = send_login_otp(authenticated_user)

        if otp_sent or settings.MASTER_OTP_ENABLED:
            logger.info(
                "Login credentials accepted, OTP challenge issued",
                extra={
                    "event": "identity.login.otp_challenge_issued",
                    "user_id": str(authenticated_user.id),
                    "master_otp_enabled": bool(settings.MASTER_OTP_ENABLED),
                },
            )
            return Response(
                {
                    "message": _(
                        "Authentication successful. Please check your email for the verification code.",
                    ),
                    "requires_otp": True,
                    "email": authenticated_user.email,
                },
                status=status.HTTP_200_OK,
            )

        return Response(
            {
                "errors": [
                    {
                        "detail": _(
                            "Authentication successful but failed to send verification code. "
                            "Please try again.",
                        ),
                        "code": "failed_to_send_verification_code",
                    },
                ],
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    def _handle_failed_authentication(
        self: "TokenObtainPairView",
        username: str,
        failures_key: str,
        lockout_key: str,
        max_attempts: int,
        lockout_seconds: int,
    ) -> Response:
        """Handle failed authentication by incrementing failures and applying lockout.

        Args:
            username: Username/email
            failures_key: Cache key for failure count
            lockout_key: Cache key for lockout status
            max_attempts: Maximum allowed failed attempts
            lockout_seconds: Lockout duration in seconds

        Returns:
            Response with error status
        """
        failures = int(cache.get(failures_key, 0)) + 1
        cache.set(failures_key, failures, timeout=lockout_seconds * 2)
        logger.warning(
            "Login authentication failed",
            extra={
                "event": "identity.login.failed.invalid_credentials",
                "username": username,
                "failures_count": failures,
            },
        )

        if failures >= max_attempts:
            locked_until = time.time() + lockout_seconds
            cache.set(lockout_key, locked_until, timeout=lockout_seconds)
            logger.warning(
                "Login lockout activated",
                extra={
                    "event": "identity.login.lockout.activated",
                    "username": username,
                    "lockout_seconds": lockout_seconds,
                },
            )
            return Response(
                {
                    "errors": [
                        {
                            "detail": _(
                                "Too many failed login attempts. "
                                "Please try again later after %(seconds)s seconds.",
                            )
                            % {"seconds": lockout_seconds},
                            "code": "login_temporarily_blocked",
                            "retry_after_seconds": lockout_seconds,
                        },
                    ],
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        return Response(
            {
                "errors": [
                    {
                        "detail": _("Invalid email or password."),
                        "code": "invalid_email_or_password",
                    },
                ],
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    def post(
        self: "TokenObtainPairView",
        request: Request,
        *args: object,
        **kwargs: object,
    ) -> Response:
        """Handle login with temporary lockout after repeated failures.

        Lockout behavior:
        - After 5 failed attempts, user is blocked for 15 minutes
        - Each new failed attempt during the block period renews the 15-minute block
        - Only successful login resets the failure counter and lockout
        """
        username = (
            (request.data.get("email") or request.data.get("username") or "")
            .strip()
            .lower()
        )

        if not username:
            return super().post(request, *args, **kwargs)

        max_attempts = int(
            getattr(settings, "LOGIN_MAX_FAILED_ATTEMPTS", _LOGIN_MAX_FAILED_ATTEMPTS),
        )
        lockout_seconds = int(
            getattr(settings, "LOGIN_LOCKOUT_SECONDS", _LOGIN_LOCKOUT_SECONDS),
        )

        failures_key = f"login:failures:{username}"
        lockout_key = f"login:lockout:{username}"

        # Check if user is currently locked out
        lockout_response = self._check_lockout(lockout_key)
        if lockout_response:
            return lockout_response

        # Authenticate user
        password = request.data.get("password")
        authenticated_user = None
        if password:
            authenticated_user = self._authenticate_user(request, username, password)

        # Handle authentication result
        if authenticated_user:
            return self._handle_successful_authentication(
                authenticated_user,
                failures_key,
                lockout_key,
            )

        return self._handle_failed_authentication(
            username,
            failures_key,
            lockout_key,
            max_attempts,
            lockout_seconds,
        )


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
    """Get current user profile.

    GET /api/v1/auth/profile/

    - For LOCAL provider (public) accounts:
      Returns basic user information only (no roles/permissions tree).
    - For other providers (employee / Keycloak, etc.):
      Returns detailed profile with permissions and roles.
    """
    # AccessContextMiddleware attaches `identity_id` to request from JWT claims
    identity_id = getattr(request, "identity_id", None)
    identity_account = None
    if identity_id:
        # Use the specific identity from the token (current login context)
        identity_account = IdentityProviderAccount.objects.filter(
            id=identity_id,
            user=request.user,
            is_active=True,
        ).first()
    if (
        identity_account is not None
        and identity_account.provider == ProvidersChoices.LOCAL
    ):
        # Public/local profile: return basic user data only
        serializer = UserSerializer(request.user)
    else:
        # Employee / non-local profile: return detailed permissions/roles
        serializer = UserPermissionDetailSerializer(request.user)

    return Response(serializer.data, status=status.HTTP_200_OK)


@api_view(["PATCH", "PUT"])
@permission_classes([IsAuthenticated])
def update_user_profile(request: Request) -> Response:
    """Update user profile (LOCAL provider users only).

    PATCH/PUT /api/v1/auth/profile/update/
    - Updates phone_number only
    - Only available for users with LOCAL provider accounts
    - Request body: {"phone_number": "+962791234567"}
    """
    identity_id = getattr(request, "identity_id", None)
    local_identity = None
    if identity_id:
        # Use the specific identity from the token (current login context)
        local_identity = IdentityProviderAccount.objects.filter(
            id=identity_id,
            user=request.user,
            is_active=True,
        ).first()
    # Check if user has LOCAL provider account
    if not local_identity:
        return Response(
            {
                "errors": [
                    {
                        "detail": _(
                            "Only users with LOCAL provider accounts can update their profile.",
                        ),
                        "code": "local_provider_required",
                    },
                ],
            },
            status=status.HTTP_403_FORBIDDEN,
        )

    serializer = UpdatePhoneNumberSerializer(
        data=request.data,
        partial=request.method == "PATCH",
        context={"request": request},
    )
    serializer.is_valid(raise_exception=True)

    # Update phone number
    request.user.phone_number = serializer.validated_data["phone_number"]
    request.user.save(update_fields=["phone_number", "updated_at"])

    # Return updated profile
    profile_serializer = UserPermissionDetailSerializer(request.user)
    return Response(profile_serializer.data, status=status.HTTP_200_OK)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def delete_user_account(request: Request) -> Response:
    """Delete the authenticated user's account (LOCAL provider users only).

    DELETE /api/v1/auth/profile/delete/

    Behavior:
    - Only users with an active LOCAL IdentityProviderAccount can delete their account.
    - Requires the current password for confirmation.
    - Password can be RSA-encrypted with ENC: prefix.
    - Performs a soft delete by deactivating the user and all identity accounts.
    """
    identity_id = getattr(request, "identity_id", None)
    local_identity = None
    if identity_id:
        # Use the specific identity from the token (current login context)
        local_identity = IdentityProviderAccount.objects.filter(
            id=identity_id,
            user=request.user,
            is_active=True,
        ).first()

    if not local_identity:
        return Response(
            {
                "errors": [
                    {
                        "detail": _(
                            "Only users with LOCAL provider accounts can delete their account.",
                        ),
                        "code": "local_provider_required",
                    },
                ],
            },
            status=status.HTTP_403_FORBIDDEN,
        )

    serializer = DeleteAccountSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    password = serializer.validated_data["password"]

    # Verify password
    if not request.user.check_password(password):
        return Response(
            {
                "errors": [
                    {
                        "detail": _("Invalid password."),
                        "code": "invalid_password",
                    },
                ],
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    # Block deletion if the user has any active workflow applications
    from workflow.models import WorkflowExecutionStatusChoices, WorkflowInstance

    has_active_application = WorkflowInstance.objects.filter(
        submitted_by=request.user,
        status__in=[
            WorkflowExecutionStatusChoices.DRAFT,
            WorkflowExecutionStatusChoices.SUBMITTED,
            WorkflowExecutionStatusChoices.ACTIVE,
            WorkflowExecutionStatusChoices.PAUSED,
        ],
    ).exists()

    if has_active_application:
        return Response(
            {
                "errors": [
                    {
                        "detail": _(
                            "You cannot delete your account while you have active applications. "
                            "Please wait for them to be processed or cancel them first.",
                        ),
                        "code": "active_application_exists",
                    },
                ],
            },
            status=status.HTTP_409_CONFLICT,
        )

    # Hard delete: permanently remove user and related identity accounts.
    # Clear simple_history's request context so historical records created during
    # CASCADE deletes get history_user_id=NULL. Otherwise they would reference
    # the user being deleted and cause IntegrityError when the user row is removed.
    user_to_delete = request.user
    had_request = hasattr(HistoricalRecords.context, "request")
    old_request = getattr(HistoricalRecords.context, "request", None)
    if had_request:
        delattr(HistoricalRecords.context, "request")
    try:
        user_to_delete.delete()
    finally:
        if had_request and old_request is not None:
            HistoricalRecords.context.request = old_request

    return Response(
        {"success": True, "message": _("Account has been deleted successfully.")},
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def change_user_password(request: Request) -> Response:
    """Change the authenticated LOCAL user's password.

    POST /api/v1/auth/profile/change-password/

    Behavior:
    - Only users with an active LOCAL IdentityProviderAccount can change their password.
    - Requires the current (old) password and a new password.
    - New password cannot be the same as the current password.
    - Passwords can be RSA-encrypted with ENC: prefix.
    - On success, sends a confirmation email notification.
    """
    identity_id = getattr(request, "identity_id", None)
    local_identity = None
    if identity_id:
        # Use the specific identity from the token (current login context)
        local_identity = IdentityProviderAccount.objects.filter(
            id=identity_id,
            user=request.user,
            is_active=True,
        ).first()
    # Ensure user has a LOCAL provider account
    if not local_identity:
        return Response(
            {
                "errors": [
                    {
                        "detail": _(
                            "Password change is only available for users with a LOCAL provider account.",
                        ),
                        "code": "local_provider_required",
                    },
                ],
            },
            status=status.HTTP_403_FORBIDDEN,
        )

    serializer = ChangePasswordSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    old_password = serializer.validated_data["old_password"]
    new_password = serializer.validated_data["new_password"]

    # Verify old password
    if not request.user.check_password(old_password):
        return Response(
            {
                "errors": [
                    {
                        "detail": _("Invalid old password."),
                        "code": "invalid_old_password",
                    },
                ],
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    # Do not allow using the same password as the current one
    if request.user.check_password(new_password):
        return Response(
            {
                "errors": [
                    {
                        "detail": _(
                            "New password cannot be the same as the current password.",
                        ),
                        "code": "password_same_as_current",
                    },
                ],
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    # Update password
    request.user.set_password(new_password)
    request.user.save(update_fields=["password", "updated_at"])

    # Send confirmation notification (email)
    from notifications.models import NotificationChannel, NotificationType
    from notifications.services import create_notification

    create_notification(
        user=request.user,
        notification_type=NotificationType.PASSWORD_CHANGED,
        channels=[NotificationChannel.EMAIL],
    )

    return Response(
        {"message": _("Password has been changed successfully.")},
        status=status.HTTP_200_OK,
    )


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
            "captcha_key": "<captcha-key-from-captcha-endpoint>",  # Required
            "captcha_value": "<captcha-typed-answer-from-user>",  # Required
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

        user = serializer.save()
        logger.info(
            "Citizen registration completed",
            extra={
                "event": "identity.registration.completed",
                "user_id": str(user.id),
                "email": user.email,
            },
        )

        return Response(serializer.data, status=status.HTTP_201_CREATED)


class VerifyOTPView(APIView):
    """Verify OTP code for registration, login, or password reset.

    POST /api/v1/auth/verify-otp/
    Request body (JSON):
        {
            "email": "user@example.com",
            "code": "123456",
            "purpose": "LOGIN"  // REGISTRATION, LOGIN, or PASSWORD_RESET
        }

    Returns:
        - For REGISTRATION: JSON response with success status and user info (no tokens)
        - For LOGIN: JSON response with access and refresh tokens
        - For PASSWORD_RESET: JSON response with success status (to be implemented)
    """

    permission_classes = [AllowAny]

    def _get_user_for_purpose(
        self: "VerifyOTPView",
        email: str,
        purpose: str,
    ) -> tuple[User | None, Response | None]:
        """Get user based on OTP purpose and validate requirements.

        Returns:
            Tuple of (user, error_response). If user is None, error_response contains the error.
        """
        from identity.models import OTPVerificationPurposeChoices

        if purpose == OTPVerificationPurposeChoices.REGISTRATION:
            # Registration: user must be unverified
            try:
                user = User.objects.get(
                    email__iexact=email,
                    is_active=True,
                    is_verified=False,
                )
                return user, None
            except User.DoesNotExist:
                return None, Response(
                    {
                        "errors": [
                            {
                                "detail": _(
                                    "User not found or already verified.",
                                ),
                                "code": "user_not_found_or_already_verified",
                            },
                        ],
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )

        if purpose == OTPVerificationPurposeChoices.LOGIN:
            # Login: allow both verified and unverified users (unverified can verify via login OTP)
            try:
                user = User.objects.get(email__iexact=email, is_active=True)
            except User.DoesNotExist:
                return None, Response(
                    {
                        "errors": [
                            {
                                "detail": _(
                                    "User not found.",
                                ),
                                "code": "user_not_found",
                            },
                        ],
                    },
                    status=status.HTTP_404_NOT_FOUND,
                )

            # Verify user has LOCAL provider
            local_identity = IdentityProviderAccount.objects.filter(
                user=user,
                provider=ProvidersChoices.LOCAL,
                is_active=True,
            ).first()

            if not local_identity:
                return None, Response(
                    {
                        "errors": [
                            {
                                "detail": _(
                                    "Email/password login is not available for this account.",
                                ),
                                "code": "login_not_available_for_account",
                            },
                        ],
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            return user, None

        # PASSWORD_RESET or other purposes
        try:
            user = User.objects.get(email__iexact=email, is_active=True)
            return user, None
        except User.DoesNotExist:
            return None, Response(
                {
                    "errors": [
                        {
                            "detail": _("User not found."),
                            "code": "user_not_found",
                        },
                    ],
                },
                status=status.HTTP_404_NOT_FOUND,
            )

    def post(self: "VerifyOTPView", request: Request) -> Response:
        """Handle OTP verification POST request."""
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        code = serializer.validated_data["code"]
        purpose = serializer.validated_data["purpose"]

        from identity.models import OTPVerificationPurposeChoices

        # Get user and validate requirements
        user, error_response = self._get_user_for_purpose(email, purpose)
        if error_response:
            logger.warning(
                "OTP verification precheck failed",
                extra={
                    "event": "identity.otp.verify.precheck_failed",
                    "purpose": purpose,
                    "email": email,
                },
            )
            return error_response

        # Verify OTP based on purpose
        if purpose == OTPVerificationPurposeChoices.REGISTRATION:
            from identity.services import verify_registration_otp

            is_valid, message = verify_registration_otp(user, code)

            if is_valid and user.is_verified:
                logger.info(
                    "OTP verification succeeded",
                    extra={
                        "event": "identity.otp.verify.succeeded",
                        "purpose": purpose,
                        "user_id": str(user.id),
                    },
                )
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

            if not is_valid:
                logger.warning(
                    "OTP verification failed",
                    extra={
                        "event": "identity.otp.verify.failed",
                        "purpose": purpose,
                        "user_id": str(user.id),
                    },
                )
                return Response(
                    {
                        "errors": [
                            {
                                "detail": message,
                                "code": "invalid_otp_code",
                            },
                        ],
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Valid OTP but user not yet marked verified (edge case)
            return Response(
                {
                    "message": message,
                },
                status=status.HTTP_200_OK,
            )

        if purpose == OTPVerificationPurposeChoices.LOGIN:
            from identity.services import verify_login_otp

            is_valid, message = verify_login_otp(user, code)

            if not is_valid:
                logger.warning(
                    "OTP verification failed",
                    extra={
                        "event": "identity.otp.verify.failed",
                        "purpose": purpose,
                        "user_id": str(user.id),
                    },
                )
                return Response(
                    {
                        "errors": [
                            {
                                "detail": message,
                                "code": "invalid_otp_code",
                            },
                        ],
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # OTP verified successfully - generate and return JWT tokens
            # Ensure user has identity account attached for token generation
            from identity.models import IdentityProviderAccount

            identity_account = IdentityProviderAccount.objects.filter(
                user=user,
                provider=ProvidersChoices.LOCAL,
                is_active=True,
            ).first()

            if not identity_account:
                return Response(
                    {
                        "errors": [
                            {
                                "detail": _(
                                    "User does not have a valid local identity account.",
                                ),
                                "code": "user_missing_local_identity",
                            },
                        ],
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Attach identity account to user for token generation
            user._identity_account = identity_account

            # Generate tokens using the custom serializer
            refresh_token = CustomTokenObtainPairSerializer.get_token(user)
            access_token = refresh_token.access_token
            logger.info(
                "Login OTP verified, JWT tokens issued",
                extra={
                    "event": "identity.login.tokens_issued",
                    "user_id": str(user.id),
                },
            )

            return Response(
                {
                    "access": str(access_token),
                    "refresh": str(refresh_token),
                },
                status=status.HTTP_200_OK,
            )

        if purpose == OTPVerificationPurposeChoices.PASSWORD_RESET:
            from identity.services import generate_password_reset_token, verify_password_reset_otp

            is_valid, message = verify_password_reset_otp(user, code)

            if not is_valid:
                logger.warning(
                    "OTP verification failed",
                    extra={
                        "event": "identity.otp.verify.failed",
                        "purpose": purpose,
                        "user_id": str(user.id),
                    },
                )
                return Response(
                    {
                        "errors": [
                            {
                                "detail": message,
                                "code": "invalid_otp_code",
                            },
                        ],
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # OTP verified successfully - generate password reset token
            reset_token = generate_password_reset_token(user)
            logger.info(
                "Password reset OTP verified, reset token issued",
                extra={
                    "event": "identity.password_reset.token_issued",
                    "user_id": str(user.id),
                },
            )

            return Response(
                {
                    "message": message,
                    "reset_token": reset_token,
                },
                status=status.HTTP_200_OK,
            )

        # Other purposes - not implemented
        return Response(
            {
                "errors": [
                    {
                        "detail": _(
                            "OTP verification for %(purpose)s is not yet implemented.",
                        )
                        % {"purpose": purpose},
                        "code": "otp_purpose_not_implemented",
                    },
                ],
            },
            status=status.HTTP_501_NOT_IMPLEMENTED,
        )


class ResendOTPView(APIView):
    """Resend OTP code for registration, login, or password reset.

    POST /api/v1/auth/resend-otp/
    Request body (JSON):
        {
            "email": "user@example.com",
            "purpose": "LOGIN"  // REGISTRATION, LOGIN, or PASSWORD_RESET
        }

    Returns:
        JSON response with success status.
    """

    permission_classes = [AllowAny]

    def _get_user_for_registration(
        self: "ResendOTPView",
        email: str,
    ) -> tuple[User | None, Response | None]:
        """Get user for REGISTRATION purpose (must be unverified)."""
        try:
            user = User.objects.get(
                email__iexact=email,
                is_active=True,
                is_verified=False,
            )
            return user, None
        except User.DoesNotExist:
            return None, Response(
                {
                    "errors": [
                        {
                            "detail": _(
                                "User not found or already verified.",
                            ),
                            "code": "user_not_found_or_already_verified",
                        },
                    ],
                },
                status=status.HTTP_404_NOT_FOUND,
            )

    def _get_user_for_login(
        self: "ResendOTPView",
        email: str,
    ) -> tuple[User | None, Response | None]:
        """Get user for LOGIN purpose (allow both verified and unverified + LOCAL provider)."""
        from identity.models import IdentityProviderAccount

        try:
            user = User.objects.get(email__iexact=email, is_active=True)
        except User.DoesNotExist:
            return None, Response(
                {
                    "errors": [
                        {
                            "detail": _(
                                "User not found.",
                            ),
                            "code": "user_not_found",
                        },
                    ],
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        local_identity = IdentityProviderAccount.objects.filter(
            user=user,
            provider=ProvidersChoices.LOCAL,
            is_active=True,
        ).first()

        if not local_identity:
            return None, Response(
                {
                    "errors": [
                        {
                            "detail": _(
                                "Email/password login is not available for this account.",
                            ),
                            "code": "login_not_available_for_account",
                        },
                    ],
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return user, None

    def _get_user_for_password_reset(
        self: "ResendOTPView",
        email: str,
    ) -> tuple[User | None, Response | None]:
        """Get user for PASSWORD_RESET purpose (allow both verified and unverified + LOCAL provider).

        Returns:
            (user, None) if eligible, (None, None) otherwise to avoid leaking
            user existence to the caller.
        """
        from identity.models import IdentityProviderAccount

        try:
            user = User.objects.get(email__iexact=email, is_active=True)
        except User.DoesNotExist:
            return None, None

        local_identity = IdentityProviderAccount.objects.filter(
            user=user,
            provider=ProvidersChoices.LOCAL,
            is_active=True,
        ).first()

        if not local_identity:
            return None, None

        return user, None

    def _get_user_for_purpose(
        self: "ResendOTPView",
        email: str,
        purpose: str,
    ) -> tuple[User | None, Response | None]:
        """Get user based on OTP purpose and validate requirements."""
        from identity.models import OTPVerificationPurposeChoices

        if purpose == OTPVerificationPurposeChoices.REGISTRATION:
            return self._get_user_for_registration(email)

        if purpose == OTPVerificationPurposeChoices.LOGIN:
            return self._get_user_for_login(email)

        if purpose == OTPVerificationPurposeChoices.PASSWORD_RESET:
            return self._get_user_for_password_reset(email)

        # Other purposes - default: require active user
        try:
            user = User.objects.get(email__iexact=email, is_active=True)
            return user, None
        except User.DoesNotExist:
            return None, Response(
                {
                    "errors": [
                        {
                            "detail": _("User not found."),
                            "code": "user_not_found",
                        },
                    ],
                },
                status=status.HTTP_404_NOT_FOUND,
            )

    def post(self: "ResendOTPView", request: Request) -> Response:
        """Handle resend OTP POST request."""
        serializer = ResendOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        purpose = serializer.validated_data["purpose"]

        # Get user and validate requirements
        user, error_response = self._get_user_for_purpose(email, purpose)
        if error_response:
            return error_response

        from identity.models import OTPVerificationPurposeChoices

        # For PASSWORD_RESET, if user is None we should behave as if success
        # to avoid leaking whether the email is registered.
        if purpose == OTPVerificationPurposeChoices.PASSWORD_RESET and user is None:
            return Response(
                {
                    "message": _("OTP sent successfully to your email."),
                },
                status=status.HTTP_200_OK,
            )

        # Resend OTP
        from identity.services import resend_otp

        success, message = resend_otp(user, purpose)

        if success:
            return Response(
                {
                    "message": message,
                },
                status=status.HTTP_200_OK,
            )

        return Response(
            {
                "errors": [
                    {
                        "detail": message,
                        "code": "otp_resend_failed",
                    },
                ],
            },
            status=status.HTTP_400_BAD_REQUEST,
        )


class ResetPasswordView(APIView):
    """Reset password using a password reset token.

    POST /api/v1/auth/reset-password/
    Request body (JSON):
        {
            "email": "citizen@example.com",
            "token": "<reset-token-from-otp-verification>",
            "new_password": "ENC:base64_encoded_encrypted_password"
        }

    Behavior:
        - Verifies the reset token
        - Ensures the new password is not the same as the current password
        - Updates the user's password and marks the token as used
    """

    permission_classes = [AllowAny]

    def post(self: "ResetPasswordView", request: Request) -> Response:
        """Handle password reset POST request."""
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        raw_token = serializer.validated_data["token"]
        new_password = serializer.validated_data["new_password"]

        from identity.models import PasswordResetToken

        # Verify token
        token = PasswordResetToken.verify_token(raw_token)
        if not token or not token.is_valid():
            return Response(
                {
                    "errors": [
                        {
                            "detail": _(
                                "Invalid or expired password reset token.",
                            ),
                            "code": "invalid_or_expired_reset_token",
                        },
                    ],
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Get user from token and ensure user is still active
        user = token.user
        if not user.is_active:
            return Response(
                {
                    "errors": [
                        {
                            "detail": _(
                                "Invalid or expired password reset token.",
                            ),
                            "code": "invalid_or_expired_reset_token",
                        },
                    ],
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Do not allow using the same password
        if user.check_password(new_password):
            return Response(
                {
                    "errors": [
                        {
                            "detail": _(
                                "New password cannot be the same as the current password.",
                            ),
                            "code": "password_same_as_current",
                        },
                    ],
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Update password
        user.set_password(new_password)
        user.save(update_fields=["password", "updated_at"])

        # Mark token as used
        token.used_at = timezone.now()
        token.save(update_fields=["used_at", "updated_at"])

        audit_log(
            actor=None,
            action="password_reset",
            module=AuditModuleChoices.USERS,
            request=request,
            additional_data={"user_email": user.email},
        )

        return Response(
            {"success": True, "message": _("Password has been reset successfully.")},
            status=status.HTTP_200_OK,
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


class LogoutView(APIView):
    """Logout from our app (local logout).

    Notes:
    - This blacklists the JWT refresh token.
    - The JWT refresh token MUST be provided in the POST request body as `refresh_token`.
      Frontend should extract it from cookies and send it explicitly.

    POST /api/v1/auth/logout/
    Request body (JSON):
        {
            "refresh_token": "jwt_refresh_token_here"
        }

    Returns:
        JSON response with success status.
    """

    def post(self: "LogoutView", request: Request) -> Response:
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
