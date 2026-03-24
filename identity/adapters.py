"""django-allauth adapters for integrating Keycloak with our identity models."""

from __future__ import annotations

import logging
from typing import Any, Optional

from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.socialaccount.models import SocialLogin
from django.conf import settings
from django.http import HttpRequest

from identity.models import IdentityProviderAccount, ProvidersChoices, Role, User, UserRole

logger = logging.getLogger(__name__)


def _pick_oidc_data(extra_data: dict[str, Any]) -> dict[str, Any]:
    """Pick the most useful claim set from allauth OpenID Connect extra_data.

    allauth stores OIDC data as:
    - {"userinfo": {...}, "id_token": {...}}   (newer)
    - or sometimes directly as the decoded claims
    """
    if isinstance(extra_data.get("userinfo"), dict):
        return extra_data["userinfo"]
    if isinstance(extra_data.get("id_token"), dict):
        return extra_data["id_token"]
    return extra_data


def _safe_keys(d: Any) -> list[str]:
    """Return sorted keys if `d` is a dict, else [] (for safe debug logging)."""
    if isinstance(d, dict):
        return sorted([str(k) for k in d.keys()])
    return []


def _mask(s: Any) -> str:
    """Mask potentially sensitive strings for logs."""
    if not s:
        return ""
    text = str(s)
    if len(text) <= 8:
        return "***"
    return f"{text[:4]}...{text[-4:]}"


def _should_handle_sociallogin(provider: str, expected_provider_id: str) -> bool:
    """Return True if this sociallogin should be handled by our Keycloak adapter."""
    return provider in {"openid_connect", expected_provider_id}


def _extract_claims(
    extra_data: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return (raw_extra_data, picked_claims_dict)."""
    raw = extra_data or {}
    picked = _pick_oidc_data(raw)
    return raw, picked


def _build_full_name(data: dict[str, Any], email: Optional[str]) -> str:
    preferred_username: str = data.get("preferred_username") or ""
    return (
        data.get("name")
        or " ".join(
            [
                data.get("given_name") or "",
                data.get("family_name") or "",
            ],
        ).strip()
        or preferred_username
        or (email or "")
        or "Keycloak User"
    )


def _normalize_email(email: Optional[str]) -> Optional[str]:
    """Normalize email for case-insensitive identity matching/storage."""
    if not email:
        return None
    return email.strip().lower()


def _upsert_user(email: Optional[str], full_name: str) -> User:
    email = _normalize_email(email)
    if email:
        user = User.objects.filter(email__iexact=email).first()
        if not user:
            user = User.objects.create(
                email=email,
                full_name=full_name,
                is_active=True,
                is_verified=True,  # Keycloak users are auto-verified
            )
    else:
        user = User.objects.create(
            full_name=full_name,
            is_active=True,
            is_verified=True,  # Keycloak users are auto-verified
        )

    if full_name and user.full_name != full_name:
        user.full_name = full_name
    if email and user.email != email:
        user.email = email
    if not user.is_active:
        user.is_active = True
    if not user.is_verified:
        user.is_verified = True  # Ensure Keycloak users are verified
    user.save()
    return user


def _upsert_identity_account(
    user: User,
    external_user_id: str,
    metadata: dict[str, Any],
) -> tuple[IdentityProviderAccount, bool]:
    identity_account, created = IdentityProviderAccount.objects.get_or_create(
        provider=ProvidersChoices.KEYCLOAK,
        external_user_id=str(external_user_id),
        defaults={
            "user": user,
            "allows_citizen_context": False,
            "allows_employee_context": True,
            "is_active": True,
            "metadata": metadata,
        },
    )

    if not created:
        identity_account.user = user
        identity_account.is_active = True
        identity_account.allows_citizen_context = False
        identity_account.allows_employee_context = True
        identity_account.metadata = metadata
        identity_account.save()
    return identity_account, created


def _extract_keycloak_refresh_token(
    sociallogin: SocialLogin,
) -> str | None:
    """Extract Keycloak refresh token from sociallogin token.

    Returns the refresh token from sociallogin.token.token_secret, or None if not available.
    """
    token = getattr(sociallogin, "token", None)
    refresh_token = getattr(token, "token_secret", None)
    if getattr(settings, "KEYCLOAK_DEBUG", False):
        logger.info(
            "[KEYCLOAK] extract_refresh_token: token_present=%s refresh_token_present=%s refresh_token_len=%s",
            bool(token),
            bool(refresh_token),
            (len(refresh_token) if isinstance(refresh_token, str) else None),
        )
    return refresh_token


def _save_keycloak_refresh_token_to_redis(
    user_id: str,
    refresh_token: str,
) -> None:
    """Save Keycloak refresh token to Redis using user_id as key.

    Args:
        user_id: User's ID (UUID string)
        refresh_token: Keycloak refresh token to store
    """
    try:
        from django.core.cache import cache

        # Key format: keycloak_refresh_token:{user_id}
        cache_key = f"keycloak_refresh_token:{user_id}"
        # TTL: 7 days (604800 seconds) - matches JWT refresh token lifetime
        cache.set(cache_key, refresh_token, timeout=604800)
        if getattr(settings, "KEYCLOAK_DEBUG", False):
            logger.info(
                "[KEYCLOAK] adapter: saved refresh_token to Redis (user_id=%s, key=%s)",
                user_id,
                cache_key,
            )
    except Exception as e:
        logger.warning(
            "[KEYCLOAK] adapter: could not save refresh_token to Redis: %s",
            str(e),
        )


def _get_keycloak_refresh_token_from_redis(
    user_id: str,
) -> str | None:
    """Get Keycloak refresh token from Redis using user_id as key.

    Args:
        user_id: User's ID (UUID string)

    Returns:
        Keycloak refresh token if found, None otherwise
    """
    try:
        from django.core.cache import cache

        cache_key = f"keycloak_refresh_token:{user_id}"
        refresh_token = cache.get(cache_key)
        if getattr(settings, "KEYCLOAK_DEBUG", False):
            logger.info(
                "[KEYCLOAK] retrieved refresh_token from Redis (user_id=%s, found=%s)",
                user_id,
                bool(refresh_token),
            )
        return refresh_token
    except Exception as e:
        logger.warning(
            "[KEYCLOAK] could not retrieve refresh_token from Redis: %s",
            str(e),
        )
        return None


class KeycloakSocialAccountAdapter(DefaultSocialAccountAdapter):
    """Map Keycloak social logins to our canonical User + IdentityProviderAccount.

    This adapter:
    - Creates/updates `User`
    - Creates/updates `IdentityProviderAccount` with `provider=KEYCLOAK`
    - Forces context eligibility to EMPLOYEE only
    - Attaches `user._identity_account` so our JWT serializer can embed:
      `access_context` + `identity_id`
    """

    provider_id = "keycloak"

    def pre_social_login(
        self: "KeycloakSocialAccountAdapter",
        request: HttpRequest,
        sociallogin: SocialLogin,
    ) -> None:  # type: ignore[override]
        """Hook called right after successful provider authentication."""
        if not sociallogin.account:
            return

        # Depending on allauth provider configuration, this can be:
        # - "openid_connect" (provider class id), or
        # - the SocialApp.provider_id (e.g. "keycloak")
        if not _should_handle_sociallogin(
            sociallogin.account.provider,
            self.provider_id,
        ):
            return

        extra_data, data = _extract_claims(sociallogin.account.extra_data or {})

        if getattr(settings, "KEYCLOAK_DEBUG", False):
            logger.info(
                "[KEYCLOAK] pre_social_login: provider=%s app_provider_id=%s extra_data_keys=%s picked_keys=%s",
                sociallogin.account.provider,
                getattr(getattr(sociallogin, "app", None), "provider_id", None),
                _safe_keys(extra_data),
                _safe_keys(data),
            )

        external_user_id = data.get("sub")
        if not external_user_id:
            logger.error(
                "[KEYCLOAK] missing 'sub' claim. extra_data_keys=%s picked_keys=%s",
                _safe_keys(extra_data),
                _safe_keys(data),
            )
            return

        email: Optional[str] = data.get("email")
        preferred_username: str = data.get("preferred_username") or ""
        full_name = _build_full_name(data=data, email=email)

        if getattr(settings, "KEYCLOAK_DEBUG", False):
            logger.info(
                "[KEYCLOAK] claims: sub=%s email_present=%s preferred_username_present=%s name_present=%s",
                _mask(external_user_id),
                bool(email),
                bool(preferred_username),
                bool(
                    data.get("name")
                    or data.get("given_name")
                    or data.get("family_name"),
                ),
            )

        metadata = {
            "email": email,
            "preferred_username": preferred_username,
            "realm_roles": (data.get("realm_access") or {}).get("roles", []),
            "client_roles": (
                (data.get("resource_access") or {})
                .get(getattr(settings, "KEYCLOAK_CLIENT_ID", ""), {})
                .get("roles", [])
            ),
        }

        user = _upsert_user(email=email, full_name=full_name)
        identity_account, created = _upsert_identity_account(
            user=user,
            external_user_id=str(external_user_id),
            metadata=metadata,
        )

        if getattr(settings, "KEYCLOAK_DEBUG", False):
            logger.info(
                "[KEYCLOAK] identity_account: created=%s user_id=%s identity_id=%s realm_roles=%s client_roles=%s",
                created,
                user.id,
                identity_account.id,
                len(metadata.get("realm_roles") or []),
                len(metadata.get("client_roles") or []),
            )

        # 3) Attach identity for JWT claims
        user._identity_account = (
            identity_account  # noqa: SLF001 (intentional runtime attachment)
        )

        # 4) Extract Keycloak refresh token and attach to user (for JWT embedding)
        # This avoids database queries and session CORS issues in callback
        keycloak_refresh_token = _extract_keycloak_refresh_token(
            sociallogin=sociallogin,
        )
        if keycloak_refresh_token:
            user._keycloak_refresh_token = (
                keycloak_refresh_token  # noqa: SLF001 (intentional runtime attachment)
            )
            if getattr(settings, "KEYCLOAK_DEBUG", False):
                logger.info(
                    "[KEYCLOAK] adapter: attached refresh_token to user (len=%s)",
                    (
                        len(keycloak_refresh_token)
                        if isinstance(keycloak_refresh_token, str)
                        else None
                    ),
                )

        # 5) Ensure allauth uses our user instance
        sociallogin.user = user
        sociallogin.account.user = user

        # 6) Save Keycloak refresh token to Redis (using user_id as key)
        # This is simpler and more reliable than database storage
        if keycloak_refresh_token:
            _save_keycloak_refresh_token_to_redis(
                user_id=str(user.id),
                refresh_token=keycloak_refresh_token,
            )

        # 7) Optional: sync roles from Keycloak -> Role/UserRole
        self._sync_roles_from_keycloak(user=user, extra_data=data)

    def _sync_roles_from_keycloak(
        self: "KeycloakSocialAccountAdapter",
        user: User,
        extra_data: dict[str, Any],
    ) -> None:
        """Sync roles from Keycloak token claims to local Role/UserRole."""
        realm_roles = (extra_data.get("realm_access") or {}).get("roles", []) or []
        client_roles = (extra_data.get("resource_access") or {}).get(
            getattr(settings, "KEYCLOAK_CLIENT_ID", ""),
            {},
        ).get("roles", []) or []

        all_keycloak_roles = set(realm_roles + client_roles)
        if not all_keycloak_roles:
            return

        role_mapping: dict[str, str] = getattr(settings, "KEYCLOAK_ROLE_MAPPING", {})

        for keycloak_role in all_keycloak_roles:
            role_name = role_mapping.get(keycloak_role, keycloak_role)
            try:
                role = Role.objects.get(name=role_name, is_active=True)
            except Role.DoesNotExist:
                logger.info(
                    "Keycloak role '%s' not mapped/found in Role table.",
                    role_name,
                )
                continue

            UserRole.objects.get_or_create(user=user, role=role)
