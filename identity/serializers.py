"""Serializers for identity app."""

import logging
from datetime import date

import phonenumbers
import requests
from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils.translation import gettext_lazy as _
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from identity.models import (
    IdentityProviderAccount,
    Permission,
    ProvidersChoices,
    PublicCapabilitiesChoices,
    PublicCapability,
    Role,
    RolePermission,
    User,
    UserRole,
)

logger = logging.getLogger(__name__)


def normalize_email_value(value: str) -> str:
    """Normalize email input to lowercase for consistent matching/storage."""
    return value.strip().lower()


def validate_phone_numbers(value: str) -> str:
    """Validate and format phone number using international format (E.164).

    Args:
        value (str): Raw phone number.

    Returns:
        str: E.164 formatted phone number.

    Raises:
        serializers.ValidationError: If format or number is invalid.
    """
    try:
        number = phonenumbers.parse(
            value,
            None,  # None = assume it's already in international format (e.g., +962...)
        )
        if not phonenumbers.is_valid_number(number):
            raise serializers.ValidationError(["Invalid phone number."], code="invalid")
    except phonenumbers.NumberParseException:
        raise serializers.ValidationError(
            [
                "Invalid phone number format. Use international format like +123456789.",
            ],
            code="invalid",
        )
    return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)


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

        return token


class CitizenRegistrationSerializer(serializers.Serializer):
    """Serializer for citizen registration.

    Creates a User and IdentityProviderAccount with LOCAL provider
    configured for citizen context only.
    """

    email = serializers.EmailField(
        required=True,
        help_text=_("Email address (must be unique)"),
    )
    password = serializers.CharField(
        required=True,
        write_only=True,
        min_length=8,
        help_text=_(
            "Password (minimum 8 characters). Can be RSA-encrypted with ENC: prefix.",
        ),
    )
    full_name = serializers.CharField(
        required=True,
        max_length=255,
        help_text=_("Full name"),
    )
    phone_number = serializers.CharField(
        required=True,
        max_length=20,
        help_text=_("Phone number in international format (e.g., +9627XXXXXXXX)"),
        validators=[validate_phone_numbers],
    )
    birthdate = serializers.DateField(
        required=True,
        help_text=_("Date of birth (must be at least 18 years old)"),
    )
    identity_number = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        max_length=255,
        help_text=_("Identity number (optional)"),
    )
    accept_policy = serializers.BooleanField(
        required=True,
        help_text=_("You must accept the registration policy to register."),
    )
    # captcha_token = serializers.CharField(
    #     required=True,
    #     write_only=True,
    #     help_text=_("Google reCAPTCHA v2 verification token from the frontend."),
    # )

    def validate_accept_policy(
        self: "CitizenRegistrationSerializer",
        value: bool,
    ) -> bool:
        """Validate that the user has accepted the registration policy."""
        if not value:
            raise serializers.ValidationError(
                _("You must accept the registration policy to register."),
                code="policy_not_accepted",
            )
        return value

    def validate_captcha_token(
        self: "CitizenRegistrationSerializer",
        value: str,
    ) -> str:
        """Validate captcha token against Google reCAPTCHA v2 siteverify endpoint."""
        if not value:
            raise serializers.ValidationError(
                _("Captcha verification failed."),
                code="captcha_invalid",
            )

        recaptcha_secret = getattr(settings, "RECAPTCHA_SECRET", "")
        recaptcha_siteverify_url = getattr(
            settings,
            "RECAPTCHA_SITEVERIFY_URL",
            "https://www.google.com/recaptcha/api/siteverify",
        )

        if not recaptcha_secret:
            logger.error("RECAPTCHA_SECRET is not configured")
            raise serializers.ValidationError(
                _("Captcha verification is unavailable."),
                code="captcha_unavailable",
            )

        payload = {
            "secret": recaptcha_secret,
            "response": value,
        }

        request = self.context.get("request")
        remote_ip = None
        if request:
            remote_ip = request.META.get("HTTP_X_FORWARDED_FOR") or request.META.get(
                "REMOTE_ADDR",
            )
            if remote_ip and "," in remote_ip:
                remote_ip = remote_ip.split(",")[0].strip()
        if remote_ip:
            payload["remoteip"] = remote_ip

        try:
            response = requests.post(
                recaptcha_siteverify_url,
                data=payload,
                timeout=5,
            )
            response.raise_for_status()
            result = response.json()
        except (requests.RequestException, ValueError) as exc:
            logger.warning("Google reCAPTCHA verification request failed: %s", str(exc))
            raise serializers.ValidationError(
                _("Captcha verification failed."),
                code="captcha_unreachable",
            )

        if not result.get("success", False):
            logger.info(
                "Google reCAPTCHA verification rejected token. errors=%s",
                result.get("error-codes", []),
            )
            raise serializers.ValidationError(
                _("Captcha verification failed."),
                code="captcha_invalid",
            )

        return value

    def validate_email(self: "CitizenRegistrationSerializer", value: str) -> str:
        """Validate that email is unique."""
        normalized_email = normalize_email_value(value)
        if User.objects.filter(email__iexact=normalized_email).exists():
            raise serializers.ValidationError(
                _("A user with this email already exists."),
            )
        return normalized_email

    def validate_birthdate(
        self: "CitizenRegistrationSerializer",
        value: date,
    ) -> date:
        """Validate that user is at least 18 years old."""
        today = date.today()
        age = (
            today.year
            - value.year
            - ((today.month, today.day) < (value.month, value.day))
        )

        if age < 18:
            raise serializers.ValidationError(
                _("You must be at least 18 years old to register."),
                code="age_restriction",
            )

        # Also check that birthdate is not in the future
        if value > today:
            raise serializers.ValidationError(
                _("Birthdate cannot be in the future."),
                code="invalid_date",
            )

        return value

    def validate_password(self: "CitizenRegistrationSerializer", value: str) -> str:
        """Validate password."""
        from identity.utils.encryption import RSAEncryption

        # Decrypt if encrypted
        decrypted_password = RSAEncryption.decrypt_if_encrypted(value)

        # Run Django's password validators
        validate_password(decrypted_password)

        return decrypted_password

    @transaction.atomic
    def create(
        self: "CitizenRegistrationSerializer",
        validated_data: dict,
    ) -> User:
        """Create User and IdentityProviderAccount for citizen registration."""
        # Extract password before creating user
        password = validated_data.pop("password")
        # Remove non-model fields
        validated_data.pop("accept_policy", None)
        validated_data.pop("captcha_token", None)

        # Create User (active but unverified)
        user = User.objects.create_user(
            email=validated_data["email"],
            password=password,
            full_name=validated_data["full_name"],
            phone_number=validated_data.get("phone_number") or None,
            birthdate=validated_data.get("birthdate"),
            identity_number=validated_data.get("identity_number") or None,
            accept_policy=True,
            is_active=True,  # Active, but can't log in until verified
            is_verified=False,  # Must verify both email and phone
        )

        # Create IdentityProviderAccount with citizen context only
        IdentityProviderAccount.objects.create(
            user=user,
            provider=ProvidersChoices.LOCAL,
            # Use email as external_user_id for LOCAL
            external_user_id=validated_data["email"],
            allows_citizen_context=True,
            allows_employee_context=False,  # Citizen registration = citizen context only
            is_active=True,
        )

        # Send OTP code via email
        from identity.services import send_registration_otp

        send_registration_otp(user)

        return user

    def to_representation(
        self: "CitizenRegistrationSerializer",
        instance: User,
    ) -> dict:
        """Return registration success message."""
        return {
            "message": (
                "Registration successful. Please verify your email "
                "using the OTP code sent to you."
            ),
            "requires_verification": True,
        }


class VerifyOTPSerializer(serializers.Serializer):
    """Serializer for OTP verification."""

    email = serializers.EmailField(
        required=True,
        help_text=_("Email address of the user to verify"),
    )
    code = serializers.CharField(
        required=True,
        max_length=500,  # Increased to accommodate encrypted OTP codes
        help_text=_(
            "OTP code to verify. Can be RSA-encrypted with ENC: prefix.",
        ),
    )
    purpose = serializers.ChoiceField(
        choices=[
            ("REGISTRATION", _("Registration Verification")),
            ("LOGIN", _("Login Verification")),
            ("PASSWORD_RESET", _("Password Reset")),
        ],
        required=True,
        help_text=_(
            "Purpose of the OTP verification (REGISTRATION, LOGIN, or PASSWORD_RESET)",
        ),
    )

    def validate_code(self: "VerifyOTPSerializer", value: str) -> str:
        """Validate and decrypt OTP code if encrypted."""
        from identity.utils.encryption import RSAEncryption

        # Decrypt if encrypted
        decrypted_code = RSAEncryption.decrypt_if_encrypted(value)

        # Validate length after decryption (OTP codes are typically 6 digits)
        if len(decrypted_code) > 10:
            raise serializers.ValidationError(
                _("Invalid OTP code format."),
                code="invalid",
            )

        return decrypted_code

    def validate_email(self: "VerifyOTPSerializer", value: str) -> str:
        """Normalize email for case-insensitive OTP verification lookups."""
        return normalize_email_value(value)


class ResetPasswordSerializer(serializers.Serializer):
    """Serializer for resetting password using a reset token."""

    token = serializers.CharField(
        required=True,
        help_text=_("Password reset token obtained after OTP verification."),
    )
    new_password = serializers.CharField(
        required=True,
        write_only=True,
        min_length=8,
        help_text=_(
            "New password (minimum 8 characters). Can be RSA-encrypted with ENC: prefix.",
        ),
    )

    def validate_new_password(
        self: "ResetPasswordSerializer",
        value: str,
    ) -> str:
        """Decrypt and validate the new password."""
        from identity.utils.encryption import RSAEncryption

        # Decrypt if encrypted
        decrypted_password = RSAEncryption.decrypt_if_encrypted(value)

        # Run Django's password validators
        validate_password(decrypted_password)

        return decrypted_password


class ResendOTPSerializer(serializers.Serializer):
    """Serializer for resending OTP."""

    email = serializers.EmailField(
        required=True,
        help_text=_("Email address of the user"),
    )
    purpose = serializers.ChoiceField(
        choices=[
            ("REGISTRATION", _("Registration Verification")),
            ("LOGIN", _("Login Verification")),
            ("PASSWORD_RESET", _("Password Reset")),
        ],
        required=True,
        help_text=_("Purpose of the OTP (REGISTRATION, LOGIN, or PASSWORD_RESET)"),
    )

    def validate_email(self: "ResendOTPSerializer", value: str) -> str:
        """Normalize email for case-insensitive OTP resend lookups."""
        return normalize_email_value(value)


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User model."""

    phone_country_code = serializers.SerializerMethodField()
    phone_national_number = serializers.SerializerMethodField()
    is_researcher = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "phone_number",
            "phone_country_code",
            "phone_national_number",
            "identity_number",
            "birthdate",
            "is_active",
            "is_researcher",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "created_at",
            "updated_at",
        )

    def get_phone_country_code(self: "UserSerializer", obj: User) -> int | None:
        """Return the country calling code for the user's phone number (e.g. 962)."""
        if not obj.phone_number:
            return None
        try:
            parsed = phonenumbers.parse(obj.phone_number, None)
            return str(parsed.country_code)
        except phonenumbers.NumberParseException:
            return None

    def get_phone_national_number(self: "UserSerializer", obj: User) -> str | None:
        """Return the national number without country code (e.g. 791234567)."""
        if not obj.phone_number:
            return None
        try:
            parsed = phonenumbers.parse(obj.phone_number, None)
            return str(parsed.national_number)
        except phonenumbers.NumberParseException:
            return None

    def get_is_researcher(self: "UserSerializer", obj: User) -> bool:
        """Return True if the user has a verified RESEARCHER public capability."""
        return PublicCapability.objects.filter(
            user=obj,
            capability_code=PublicCapabilitiesChoices.RESEARCHER,
            verified=True,
        ).exists()


class UpdatePhoneNumberSerializer(serializers.Serializer):
    """Serializer for updating phone number (LOCAL provider users only)."""

    phone_number = serializers.CharField(
        required=True,
        max_length=20,
        help_text=_("Phone number in international format (e.g., +9627XXXXXXXX)"),
        validators=[validate_phone_numbers],
    )


class DeleteAccountSerializer(serializers.Serializer):
    """Serializer for deleting account (LOCAL provider users only)."""

    password = serializers.CharField(
        required=True,
        write_only=True,
        help_text=_(
            "Current account password. Can be RSA-encrypted with ENC: prefix.",
        ),
    )

    def validate_password(
        self: "DeleteAccountSerializer",
        value: str,
    ) -> str:
        """Decrypt password if encrypted; actual check is done in the view."""
        from identity.utils.encryption import RSAEncryption

        return RSAEncryption.decrypt_if_encrypted(value)


class ChangePasswordSerializer(serializers.Serializer):
    """Serializer for changing user password (authenticated LOCAL users only)."""

    old_password = serializers.CharField(
        required=True,
        write_only=True,
        help_text=_(
            "Current account password. Can be RSA-encrypted with ENC: prefix.",
        ),
    )
    new_password = serializers.CharField(
        required=True,
        write_only=True,
        min_length=8,
        help_text=_(
            "New password (minimum 8 characters). Can be RSA-encrypted with ENC: prefix.",
        ),
    )

    def validate_old_password(
        self: "ChangePasswordSerializer",
        value: str,
    ) -> str:
        """Decrypt old password if encrypted; actual check is done in the view."""
        from identity.utils.encryption import RSAEncryption

        return RSAEncryption.decrypt_if_encrypted(value)

    def validate_new_password(
        self: "ChangePasswordSerializer",
        value: str,
    ) -> str:
        """Decrypt and validate the new password."""
        from identity.utils.encryption import RSAEncryption

        decrypted_password = RSAEncryption.decrypt_if_encrypted(value)
        validate_password(decrypted_password)
        return decrypted_password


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
        help_text=_("JWT refresh token to blacklist"),
    )


class SSOLogoutSerializer(serializers.Serializer):
    """Serializer for SSO logout requests."""

    refresh_token = serializers.CharField(
        required=True,
        help_text=_(
            "JWT refresh token used to identify user and retrieve Keycloak refresh token from database",
        ),
    )


# ============================================================================
# Permission Management Serializers
# ============================================================================


class PermissionSerializer(serializers.ModelSerializer):
    """Serializer for Permission model."""

    app = serializers.SerializerMethodField()
    model = serializers.SerializerMethodField()
    action = serializers.SerializerMethodField()
    role_count = serializers.SerializerMethodField()
    implies_permission_code = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = Permission
        fields = (
            "id",
            "code",
            "description_en",
            "description_ar",
            "group_name_en",
            "group_name_ar",
            "app",
            "model",
            "action",
            "role_count",
            "implies_permission_code",
            "created_at",
        )
        read_only_fields = (
            "id",
            "code",
            "created_at",
        )

    def get_app(self: "PermissionSerializer", obj: Permission) -> str:
        """Extract app name from permission code."""
        parts = obj.code.split(".")
        return parts[0] if len(parts) > 0 else ""

    def get_model(self: "PermissionSerializer", obj: Permission) -> str:
        """Extract model name from permission code."""
        parts = obj.code.split(".")
        return parts[1] if len(parts) > 1 else ""

    def get_action(self: "PermissionSerializer", obj: Permission) -> str:
        """Extract action from permission code."""
        parts = obj.code.split(".")
        if len(parts) > 2:
            action_part = parts[2]
            if "_" in action_part:
                return action_part.split("_")[0]
            return action_part
        return ""

    def get_role_count(self: "PermissionSerializer", obj: Permission) -> int:
        """Get count of roles with this permission."""
        return obj.permission_roles.count()

    def get_implies_permission_code(
        self: "PermissionSerializer",
        obj: Permission,
    ) -> str | None:
        """Get permission code that this permission implies."""
        if (
            self.get_action(obj) == "write"
            and self.get_app(obj)
            and self.get_model(obj)
        ):
            return (
                f"{self.get_app(obj)}.{self.get_model(obj)}.read_{self.get_model(obj)}"
            )
        return None


class RoleListSerializer(serializers.ModelSerializer):
    """Serializer for Role list view."""

    permission_count = serializers.SerializerMethodField()
    user_count = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = Role
        fields = (
            "id",
            "name",
            "name_ar",
            "description",
            "is_protected",
            "is_active",
            "one_user_only",
            "permission_count",
            "user_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "created_at",
            "updated_at",
        )

    def update(
        self: "RoleListSerializer",
        instance: Role,
        validated_data: dict,
    ) -> Role:
        """Update role instance with validation for one_user_only."""
        one_user_only = validated_data.get("one_user_only")

        # If trying to set one_user_only to True, check if role has more than one user
        if one_user_only is True and not instance.one_user_only:
            user_count = instance.role_users.count()
            if user_count > 1:
                raise serializers.ValidationError(
                    {
                        "one_user_only": (
                            _(
                                "Cannot set 'one_user_only' to True. "
                                "This role is currently assigned to %(user_count)s users. "
                                "Please remove users until only one remains.",
                            )
                            % {"user_count": user_count}
                        ),
                    },
                    code="invalid",
                )

        return super().update(instance, validated_data)

    def get_permission_count(self: "RoleListSerializer", obj: Role) -> int:
        """Get count of permissions assigned to this role."""
        return obj.role_permissions.count()

    def get_user_count(self: "RoleListSerializer", obj: Role) -> int:
        """Get count of users with this role."""
        return obj.role_users.count()


class RoleDetailSerializer(serializers.ModelSerializer):
    """Serializer for Role detail view with permissions and users."""

    permissions = serializers.SerializerMethodField()
    users = serializers.SerializerMethodField()
    permission_count = serializers.SerializerMethodField()
    user_count = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = Role
        fields = (
            "id",
            "name",
            "name_ar",
            "description",
            "is_protected",
            "is_active",
            "one_user_only",
            "permissions",
            "users",
            "permission_count",
            "user_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "created_at",
            "updated_at",
        )

    def get_permissions(self: "RoleDetailSerializer", obj: Role) -> list[dict]:
        """Get all permissions for this role."""
        permissions = Permission.objects.filter(
            permission_roles__role=obj,
        ).distinct()
        return PermissionSerializer(permissions, many=True).data

    def get_users(self: "RoleDetailSerializer", obj: Role) -> list[dict]:
        """Get all users with this role."""
        users = User.objects.filter(user_roles__role=obj).distinct()
        return [
            {
                "id": str(user.id),
                "email": user.email,
                "full_name": user.full_name,
            }
            for user in users
        ]

    def get_permission_count(self: "RoleDetailSerializer", obj: Role) -> int:
        """Get count of permissions assigned to this role."""
        return obj.role_permissions.count()

    def get_user_count(self: "RoleDetailSerializer", obj: Role) -> int:
        """Get count of users with this role."""
        return obj.role_users.count()


class UserWithRolesSerializer(serializers.ModelSerializer):
    """Serializer for User with roles information."""

    roles = serializers.SerializerMethodField()
    role_count = serializers.SerializerMethodField()
    effective_permission_count = serializers.SerializerMethodField()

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
            "roles",
            "role_count",
            "effective_permission_count",
            "created_at",
        )
        read_only_fields = (
            "id",
            "created_at",
        )

    def get_roles(self: "UserWithRolesSerializer", obj: User) -> list[dict]:
        """Get all roles for this user."""
        roles = Role.objects.filter(
            role_users__user=obj,
            is_active=True,
        ).distinct()
        return [
            {
                "id": str(role.id),
                "name": role.name,
                "name_ar": role.name_ar,
                "is_active": role.is_active,
                "permission_count": role.role_permissions.count(),
            }
            for role in roles
        ]

    def get_role_count(self: "UserWithRolesSerializer", obj: User) -> int:
        """Get count of roles for this user."""
        return obj.user_roles.filter(role__is_active=True).count()

    def get_effective_permission_count(
        self: "UserWithRolesSerializer",
        obj: User,
    ) -> int:
        """Get count of effective permissions for this user."""
        from identity.permissions import get_user_permissions

        permissions = get_user_permissions(obj)
        if "*" in permissions:
            # Superuser or admin role - return a large number or actual count
            return Permission.objects.count()
        return len(permissions)


class UserPermissionDetailSerializer(serializers.ModelSerializer):
    """Serializer for User with detailed permission information."""

    roles = serializers.SerializerMethodField()
    effective_permissions = serializers.SerializerMethodField()
    permissions_by_app = serializers.SerializerMethodField()

    class Meta:
        """Meta options."""

        model = User
        fields = (
            "id",
            "email",
            "full_name",
            "roles",
            "effective_permissions",
            "permissions_by_app",
            "created_at",
        )
        read_only_fields = (
            "id",
            "created_at",
        )

    def get_roles(self: "UserPermissionDetailSerializer", obj: User) -> list[dict]:
        """Get all roles for this user."""
        roles = Role.objects.filter(
            role_users__user=obj,
            is_active=True,
        ).distinct()
        return [
            {
                "id": str(role.id),
                "name": role.name,
                "name_ar": role.name_ar,
                "is_active": role.is_active,
                "permission_count": role.role_permissions.count(),
            }
            for role in roles
        ]

    def get_effective_permissions(
        self: "UserPermissionDetailSerializer",
        obj: User,
    ) -> list[dict]:
        """Get all effective permissions for this user."""
        from identity.permissions import get_user_permissions

        permission_codes = get_user_permissions(obj)
        if "*" in permission_codes:
            # Superuser or admin - return all permissions
            permissions = Permission.objects.all()
        else:
            permissions = Permission.objects.filter(code__in=permission_codes)

        result = []
        for perm in permissions:
            result.append(
                {
                    "code": perm.code,
                    "description_en": perm.description_en,
                    "description_ar": perm.description_ar,
                    "group_name_en": perm.group_name_en,
                    "group_name_ar": perm.group_name_ar,
                    "source": self._get_permission_source(obj, perm.code),
                },
            )
        return result

    def get_permissions_by_app(
        self: "UserPermissionDetailSerializer",
        obj: User,
    ) -> dict:
        """Get effective permissions grouped by app."""
        from identity.permissions import get_user_permissions

        permission_codes = get_user_permissions(obj)
        grouped = {}
        for code in permission_codes:
            if code == "*":
                continue
            app = code.split(".")[0] if "." in code else ""
            if app:
                if app not in grouped:
                    grouped[app] = []
                grouped[app].append(code)
        return grouped

    def _get_permission_source(
        self: "UserPermissionDetailSerializer",
        user: User,
        permission_code: str,
    ) -> list[str]:
        """Get which roles grant a specific permission."""
        roles = Role.objects.filter(
            role_permissions__permission__code=permission_code,
            role_users__user=user,
            is_active=True,
        ).distinct()
        return [role.name for role in roles]


# Bulk operation serializers
class BulkAssignRoleToUsersSerializer(serializers.Serializer):
    """Serializer for assigning one role to multiple users."""

    user_ids = serializers.ListField(
        child=serializers.CharField(),
        required=True,
        min_length=0,
    )

    @transaction.atomic
    def create(self: "BulkAssignRoleToUsersSerializer", validated_data: dict) -> dict:
        """Assign one role to multiple users in a single transaction."""
        user_ids = validated_data["user_ids"]
        role = self.context.get("role")
        if not role:
            raise serializers.ValidationError(_("Role context is required"))

        # Only consider users that are employees (have employee context)
        employee_users = User.objects.filter(
            id__in=user_ids,
            identity_accounts__allows_employee_context=True,
            identity_accounts__is_active=True,
        ).distinct()
        employee_user_ids = list(employee_users.values_list("id", flat=True))

        # Remove all existing user assignments for this role (for employee users only)
        existing_user_roles = UserRole.objects.filter(
            role=role,
            user_id__in=employee_user_ids,
        )
        removed_count = existing_user_roles.count()
        existing_user_roles.delete()

        # If role_ids is not empty, assign the new roles
        assigned_count = 0
        if user_ids:
            # Check if role is one_user_only and multiple users are being assigned
            if role.one_user_only and len(user_ids) > 1:
                raise serializers.ValidationError(
                    {
                        "user_ids": (
                            _(
                                "Role '%(role_name)s' can only be assigned to one user at a time. "
                                "Please provide only one user ID.",
                            )
                            % {"role_name": role.name}
                        ),
                    },
                )
            # Assign role only to employee users
            for user in employee_users:
                UserRole.objects.create(user=user, role=role)
                assigned_count += 1

        return {
            "removed_count": removed_count,
            "assigned_count": assigned_count,
            "total_users": len(user_ids),
        }


class AssignRolesToUserSerializer(serializers.Serializer):
    """Serializer for replacing all role assignments for one user.

    If role_ids is empty, removes all roles from the user.
    Otherwise, replaces all existing role assignments with the specified roles.
    """

    role_ids = serializers.ListField(
        child=serializers.CharField(),
        required=True,
        min_length=0,
    )

    @transaction.atomic
    def create(self: "AssignRolesToUserSerializer", validated_data: dict) -> dict:
        """Replace all role assignments for the user in a single transaction."""
        user = self.context.get("user")
        if not user:
            raise serializers.ValidationError(_("User context is required"))

        role_ids = validated_data["role_ids"]

        # Remove all existing role assignments for this user
        existing_user_roles = UserRole.objects.filter(user=user)
        removed_count = existing_user_roles.count()
        existing_user_roles.delete()

        # If role_ids is not empty, assign the new roles
        assigned_count = 0
        if role_ids:
            roles = Role.objects.filter(id__in=role_ids, is_active=True)
            for role in roles:
                # Check if role is one_user_only and already has a user assigned
                if role.one_user_only:
                    existing_user_role = (
                        UserRole.objects.filter(role=role).exclude(user=user).first()
                    )
                    if existing_user_role:
                        continue
                UserRole.objects.create(user=user, role=role)
                assigned_count += 1

        return {
            "removed_count": removed_count,
            "assigned_count": assigned_count,
            "total_roles": len(role_ids),
        }


class AssignPermissionsToRoleSerializer(serializers.Serializer):
    """Serializer for replacing all permission assignments for one role.

    If permission_ids is empty, removes all permissions from the role.
    Otherwise, replaces all existing permission assignments with the specified permissions.
    """

    permission_ids = serializers.ListField(
        child=serializers.CharField(),
        required=True,
        min_length=0,
    )

    @transaction.atomic
    def create(self: "AssignPermissionsToRoleSerializer", validated_data: dict) -> dict:
        """Replace all permission assignments for the role in a single transaction."""
        role = self.context.get("role")
        if not role:
            raise serializers.ValidationError(_("Role context is required"))

        permission_ids = validated_data["permission_ids"]

        # Remove all existing permission assignments for this role
        existing_role_permissions = RolePermission.objects.filter(role=role)
        removed_count = existing_role_permissions.count()
        existing_role_permissions.delete()

        # If permission_ids is not empty, assign the new permissions
        assigned_count = 0
        if permission_ids:
            permissions = Permission.objects.filter(id__in=permission_ids)
            for permission in permissions:
                RolePermission.objects.create(role=role, permission=permission)
                assigned_count += 1

        # Invalidate cache for all users with this role
        from identity.permissions import invalidate_user_permissions_cache

        for user_role in role.role_users.all():
            invalidate_user_permissions_cache(user_role.user)

        return {
            "removed_count": removed_count,
            "assigned_count": assigned_count,
            "total_permissions": len(permission_ids),
        }


class AssignPermissionToRolesSerializer(serializers.Serializer):
    """Serializer for assigning one permission to multiple roles."""

    role_ids = serializers.ListField(
        child=serializers.CharField(),
        required=True,
        min_length=0,
    )

    @transaction.atomic
    def create(self: "AssignPermissionToRolesSerializer", validated_data: dict) -> dict:
        """Assign one permission to multiple roles in a single transaction."""
        permission = self.context.get("permission")
        if not permission:
            raise serializers.ValidationError(_("Permission context is required"))

        role_ids = validated_data["role_ids"]

        # Check if any of the roles are protected
        if role_ids:
            protected_roles = Role.objects.filter(
                id__in=role_ids,
                is_protected=True,
            )
            if protected_roles.exists():
                protected_role_names = [role.name for role in protected_roles]
                raise serializers.ValidationError(
                    {
                        "error": _(
                            "Cannot assign permissions to protected roles: %(roles)s",
                        )
                        % {"roles": ", ".join(protected_role_names)},
                    },
                    code="protected_role_cannot_assign_permissions",
                )

        # Remove all existing role assignments for this permission
        existing_role_permissions = RolePermission.objects.filter(permission=permission)
        removed_count = existing_role_permissions.count()
        existing_role_permissions.delete()

        # If role_ids is not empty, assign the new roles
        assigned_count = 0
        if role_ids:
            roles = Role.objects.filter(id__in=role_ids, is_active=True)
            for role in roles:
                RolePermission.objects.create(role=role, permission=permission)
                assigned_count += 1

                # Invalidate cache for all users with this role
                from identity.permissions import invalidate_user_permissions_cache

                for user_role in role.role_users.all():
                    invalidate_user_permissions_cache(user_role.user)

        return {
            "removed_count": removed_count,
            "assigned_count": assigned_count,
            "total_roles": len(role_ids),
        }


class UserRoleAssignmentSerializer(serializers.Serializer):
    """Serializer for assigning a role to a user."""

    role_id = serializers.CharField(
        required=True,
        help_text=_("Role ID to assign"),
    )

    def validate_role_id(
        self: "UserRoleAssignmentSerializer",
        value: str,
    ) -> str:
        """Validate that role exists and is active."""
        try:
            Role.objects.get(id=value, is_active=True)
        except Role.DoesNotExist:
            raise serializers.ValidationError(
                _("Role not found or is inactive"),
                code="role_not_found",
            )
        return value

    def validate(
        self: "UserRoleAssignmentSerializer",
        attrs: dict,
    ) -> dict:
        """Validate that user doesn't already have this role."""
        role_id = attrs.get("role_id")
        user = self.context.get("user")

        if not user:
            raise serializers.ValidationError(
                {"role_id": [_("User context is required")]},
                code="missing_user_context",
            )

        # Check if user already has this role
        if UserRole.objects.filter(user=user, role_id=role_id).exists():
            raise serializers.ValidationError(
                {"role_id": [_("User already has this role")]},
                code="role_already_assigned",
            )

        return attrs

    def create(
        self: "UserRoleAssignmentSerializer",
        validated_data: dict,
    ) -> UserRole:
        """Create the user-role assignment."""
        user = self.context["user"]
        role_id = validated_data["role_id"]
        role = Role.objects.get(id=role_id)

        user_role = UserRole.objects.create(user=user, role=role)

        # Invalidate user permissions cache
        from identity.permissions import invalidate_user_permissions_cache

        invalidate_user_permissions_cache(user)

        return user_role


class RoleCloneSerializer(serializers.ModelSerializer):
    """Serializer for cloning a role."""

    name = serializers.CharField(
        required=False,
        allow_blank=False,
        help_text=_(
            "Name for the cloned role. If not provided, defaults to '{original_name} (Copy)'",
        ),
    )
    name_ar = serializers.CharField(
        required=False,
        allow_blank=False,
        help_text=_(
            "Arabic name for the cloned role. If not provided, defaults to "
            "'{original_name_ar} (نسخة)' with a numeric suffix if needed",
        ),
    )
    description = serializers.CharField(
        required=False,
        allow_blank=True,
        allow_null=True,
        help_text=_(
            "Description for the cloned role. If not provided, uses the original role's description",
        ),
    )

    class Meta:
        """Meta options."""

        model = Role
        fields = ["name", "name_ar", "description"]
        extra_kwargs = {
            "name": {"required": False},
            "name_ar": {"required": False},
            "description": {"required": False, "allow_blank": True, "allow_null": True},
        }

    def validate(
        self: "RoleCloneSerializer",
        attrs: dict,
    ) -> dict:
        """Set default values and validate context."""
        original_role = self.context.get("original_role")

        if not original_role:
            raise serializers.ValidationError(
                {"name": [_("Original role context is required")]},
                code="missing_original_role_context",
            )

        # Get name from attrs or generate default
        name = attrs.get("name")
        if not name:
            # Generate unique name if default name already exists
            base_name = f"{original_role.name} (Copy)"
            name = base_name
            counter = 2

            # Keep incrementing counter until we find a unique name
            while Role.objects.filter(name=name).exists():
                name = f"{original_role.name} (Copy {counter})"
                counter += 1
        else:
            # Validate that provided name is unique
            if Role.objects.filter(name=name).exists():
                raise serializers.ValidationError(
                    {
                        "name": [
                            _("Role with name '%(name)s' already exists.")
                            % {"name": name},
                        ],
                    },
                    code="unique",
                )

        # Update attrs with the name (in case it was generated)
        attrs["name"] = name

        name_ar = attrs.get("name_ar")
        if not name_ar:
            base_name_ar = f"{original_role.name_ar} (نسخة)"
            name_ar = base_name_ar
            counter = 2
            while Role.objects.filter(name_ar=name_ar).exists():
                name_ar = f"{original_role.name_ar} (نسخة {counter})"
                counter += 1
        else:
            if Role.objects.filter(name_ar=name_ar).exists():
                raise serializers.ValidationError(
                    {
                        "name_ar": [
                            _("Role with Arabic name '%(name_ar)s' already exists.")
                            % {"name_ar": name_ar},
                        ],
                    },
                    code="unique",
                )

        attrs["name_ar"] = name_ar

        # Set description if not provided
        if "description" not in attrs:
            attrs["description"] = original_role.description

        return attrs

    def create(
        self: "RoleCloneSerializer",
        validated_data: dict,
    ) -> Role:
        """Create the cloned role with copied permissions."""
        original_role = self.context["original_role"]

        # Create new role
        new_role = Role.objects.create(
            name=validated_data["name"],
            name_ar=validated_data["name_ar"],
            description=validated_data.get("description"),
            is_protected=False,
            is_active=original_role.is_active,
        )

        # Copy permissions
        for role_perm in original_role.role_permissions.all():
            RolePermission.objects.get_or_create(
                role=new_role,
                permission=role_perm.permission,
            )

        return new_role
