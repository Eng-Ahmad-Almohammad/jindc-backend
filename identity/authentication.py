"""Authentication backends for identity app."""

import logging
from typing import Any, Optional

from django.contrib.auth.backends import ModelBackend
from django.http import HttpRequest

from identity.models import IdentityProviderAccount, ProvidersChoices, User

logger = logging.getLogger(__name__)


class LocalAuthenticationBackend(ModelBackend):
    """Local authentication backend for users with email/password.

    Validates that the user has an active IdentityProviderAccount with LOCAL provider.
    The identity account must be created during registration - this backend only validates it exists.
    """

    def authenticate(
        self: "LocalAuthenticationBackend",
        request: HttpRequest,
        username: Optional[str] = None,
        password: Optional[str] = None,
        **kwargs: Any,
    ) -> Optional["User"]:
        """Authenticate user with email and password.

        Requires:
        - User exists, is active, and is verified
        - Password is correct
        - User has an active IdentityProviderAccount with LOCAL provider
        """
        if username is None:
            username = kwargs.get("email")
        if username is None or password is None:
            return None
        normalized_username = username.strip().lower()

        try:
            # User must be active AND verified (both email and phone verified)
            user = User.objects.get(
                email__iexact=normalized_username,
                is_active=True,
                is_verified=True,
            )
        except User.DoesNotExist:
            logger.warning("User not found or not verified: %s", normalized_username)
            return None

        # Check password
        if not user.check_password(password):
            logger.warning("Invalid password for user: %s", normalized_username)
            return None

        # Validate that user has an active LOCAL identity account
        # The identity account must be created during registration, not here
        identity_account = IdentityProviderAccount.objects.filter(
            user=user,
            provider=ProvidersChoices.LOCAL,
            is_active=True,
        ).first()

        if not identity_account:
            logger.warning(
                "User %s does not have an active LOCAL identity account. "
                "Email/password login requires a LOCAL identity account created during registration.",
                normalized_username,
            )
            return None

        # Attach identity account to user for token generation
        user._identity_account = identity_account
        return user


class ActiveDirectoryAuthenticationBackend(ModelBackend):
    """Active Directory authentication backend.

    This is a placeholder - actual LDAP integration should be implemented here.
    For now, it returns None to indicate AD authentication is not yet implemented.
    """

    def authenticate(
        self: "ActiveDirectoryAuthenticationBackend",
        request: HttpRequest,
        username: Optional[str] = None,
        password: Optional[str] = None,
        **kwargs: Any,
    ) -> Optional["User"]:
        """Authenticate user with Active Directory.

        TODO: Implement actual LDAP authentication
        - Connect to AD server
        - Verify credentials
        - Get user attributes (email, name, etc.)
        - Create/update User and IdentityProviderAccount
        """
        # Placeholder - implement actual AD authentication
        logger.warning("Active Directory authentication not yet implemented")
        return None


class GovernmentIDPAuthenticationBackend(ModelBackend):
    """Government IDP authentication backend.

    This is a placeholder - actual OAuth integration should be implemented here.
    For now, it returns None to indicate Gov IDP authentication is not yet implemented.
    """

    def authenticate(
        self: "GovernmentIDPAuthenticationBackend",
        request: HttpRequest,
        code: Optional[str] = None,
        state: Optional[str] = None,
        **kwargs: Any,
    ) -> Optional["User"]:
        """Authenticate user with Government IDP OAuth.

        TODO: Implement actual OAuth flow
        - Exchange authorization code for access token
        - Get user info from IDP
        - Create/update User and IdentityProviderAccount
        """
        # Placeholder - implement actual OAuth authentication
        logger.warning("Government IDP authentication not yet implemented")
        return None
