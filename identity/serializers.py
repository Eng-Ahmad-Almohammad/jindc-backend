"""Serializers for identity app."""

from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from identity.models import IdentityProviderAccount, User


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Custom JWT token serializer that includes access_context in token claims.

    The access_context is determined from the IdentityProviderAccount used for authentication.
    The authentication backend (LocalAuthenticationBackend) sets _identity_account on the user.
    """

    @classmethod
    def get_token(cls: "CustomTokenObtainPairSerializer", user: User) -> dict:
        """Create token with custom claims."""
        token = super().get_token(user)

        # Get identity account from user (set by LocalAuthenticationBackend during authentication)
        identity_account = getattr(user, "_identity_account", None)

        if not identity_account:
            # Fallback: try to determine from user's identities
            # This shouldn't happen in normal flow, but provides a fallback
            employee_identity = user.identity_accounts.filter(
                allows_employee_context=True,
                is_active=True,
            ).first()
            if employee_identity:
                identity_account = employee_identity
            else:
                identity_account = user.identity_accounts.filter(
                    allows_citizen_context=True,
                    is_active=True,
                ).first()

        if identity_account:
            # Determine access context based on identity eligibility
            if identity_account.allows_employee_context:
                access_context = "EMPLOYEE"
            elif identity_account.allows_citizen_context:
                access_context = "CITIZEN"
            else:
                access_context = None

            # Add custom claims to both access and refresh tokens
            token["access_context"] = access_context
            token["identity_id"] = str(identity_account.id)

            # Add Keycloak refresh token if available (for SSO logout)
            # This avoids cross-origin session cookie issues
            if identity_account.provider == "KEYCLOAK":
                keycloak_refresh_token = getattr(user, "_keycloak_refresh_token", None)
                if keycloak_refresh_token:
                    token["keycloak_refresh_token"] = keycloak_refresh_token

        return token


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User model."""

    class Meta:
        """Meta options."""

        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "phone_number",
            "identity_number",
            "is_active",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "created_at",
            "updated_at",
        )


class IdentityProviderAccountSerializer(serializers.ModelSerializer):
    """Serializer for IdentityProviderAccount model."""

    class Meta:
        """Meta options."""

        model = IdentityProviderAccount
        fields = (
            "id",
            "provider",
            "external_user_id",
            "allows_citizen_context",
            "allows_employee_context",
            "is_active",
            "created_at",
        )
        read_only_fields = (
            "id",
            "created_at",
        )


class LogoutSerializer(serializers.Serializer):
    """Serializer for logout requests."""

    refresh_token = serializers.CharField(
        required=True,
        help_text="JWT refresh token to blacklist",
    )


class SSOLogoutSerializer(serializers.Serializer):
    """Serializer for SSO logout requests."""

    refresh_token = serializers.CharField(
        required=True,
        help_text="JWT refresh token containing keycloak_refresh_token claim for back-channel logout",
    )
