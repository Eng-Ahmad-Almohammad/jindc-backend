"""Authentication backends for identity app."""

import logging
from typing import Any, Optional

from django.contrib.auth.backends import ModelBackend
from django.http import HttpRequest

from identity.models import IdentityProviderAccount, ProvidersChoices, User

logger = logging.getLogger(__name__)


class LocalAuthenticationBackend(ModelBackend):
    """Local authentication backend for users with email/password.

    Creates or retrieves IdentityProviderAccount with LOCAL provider.
    """

    def authenticate(
        self: "LocalAuthenticationBackend",
        request: HttpRequest,
        username: Optional[str] = None,
        password: Optional[str] = None,
        **kwargs: Any,
    ) -> Optional["User"]:
        """Authenticate user with email and password."""
        if username is None:
            username = kwargs.get("email")
        if username is None or password is None:
            return None

        try:
            # User must be active AND verified (both email and phone verified)
            user = User.objects.get(
                email=username,
                is_active=True,
                is_verified=True,
            )
        except User.DoesNotExist:
            logger.warning("User not found or not verified: %s", username)
            return None

        # Check password
        if not user.check_password(password):
            logger.warning("Invalid password for user: %s", username)
            return None

        # Get or create LOCAL identity account
        identity_account, created = IdentityProviderAccount.objects.get_or_create(
            user=user,
            provider=ProvidersChoices.LOCAL,
            defaults={
                "allows_citizen_context": True,
                "allows_employee_context": True,  # Change this to False when we have active directory
                "is_active": True,
            },
        )

        if not identity_account.is_active:
            logger.warning("Identity account is inactive for user: %s", username)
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
