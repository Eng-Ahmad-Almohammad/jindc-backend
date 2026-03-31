"""User models for identity app."""

import secrets
from typing import Any

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from simple_history.models import HistoricalRecords

from core.models import BaseModel


class UserManager(BaseUserManager):
    """Custom user manager where email is the unique identifier."""

    def create_user(
        self: "UserManager",
        email: str | None = None,
        password: str | None = None,
        **extra_fields: Any,
    ) -> "User":
        """Create and save a regular user with the given email and password."""
        if email:
            email = self.normalize_email(email.strip()).lower()
        user = self.model(email=email, **extra_fields)
        if password:
            user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(
        self: "UserManager",
        email: str,
        password: str | None = None,
        **extra_fields: Any,
    ) -> "User":
        """Create and save a superuser with the given email and password."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_verified", True)  # Superusers are auto-verified

        if extra_fields.get("is_staff") is not True:
            raise ValueError(_("Superuser must have is_staff=True."))
        if extra_fields.get("is_superuser") is not True:
            raise ValueError(_("Superuser must have is_superuser=True."))

        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, BaseModel):
    """Canonical system user.

    Authentication source is externalized via IdentityProviderAccount.
    All business logic should reference User, not IdentityProviderAccount.
    """

    # ---- Identity (human-readable) ----
    email = models.EmailField(
        _("Email address"),
        null=True,
        blank=True,
        unique=True,
        help_text=_("May be null for AD-only users"),
    )
    phone_number = models.CharField(
        _("Phone number"),
        max_length=20,
        null=True,
        blank=True,
        unique=True,
    )
    full_name = models.CharField(_("Full name"), max_length=255)
    birthdate = models.DateField(
        _("Birthdate"),
        null=True,
        blank=True,
        help_text=_("User's date of birth"),
    )
    identity_number = models.CharField(
        _("Identity number"),
        max_length=255,
        null=True,
        blank=True,
    )
    accept_policy = models.BooleanField(
        _("Accepted registration policy"),
        default=False,
        help_text=_("Whether the user accepted the registration policy."),
    )

    # ---- Status & Governance ----
    is_active = models.BooleanField(
        _("Active"),
        default=True,
        help_text=_(
            "Designates whether this user should be treated as active. "
            "Unselect this instead of deleting accounts. "
            "Note: Users must verify email (is_verified=True) before they can log in.",
        ),
    )
    is_verified = models.BooleanField(
        _("Verified"),
        default=False,
        help_text=_("Whether the user's email has been verified via OTP."),
    )
    is_staff = models.BooleanField(
        _("Staff status"),
        default=False,
        help_text=_("Designates whether the user can log into this admin site."),
    )

    # ---- Authentication ----
    password = models.CharField(
        _("Password"),
        max_length=128,
        blank=True,
        help_text=_("Empty for external-IDP-only users"),
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        """Meta options."""

        verbose_name = _("User")
        verbose_name_plural = _("Users")
        ordering = ["-created_at"]

    def __str__(self: "User") -> str:
        """Return string representation."""
        return self.full_name or self.email or str(self.id)

    def get_full_name(self: "User") -> str:
        """Return the full name."""
        return self.full_name

    def save(self: "User", *args: object, **kwargs: object) -> None:
        """Persist user with normalized lowercase email."""
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)


class ProvidersChoices(models.TextChoices):
    """Providers choices."""

    LOCAL = "LOCAL", _("Local")
    GOV_IDP = "GOV_IDP", _("Government IDP")
    ACTIVE_DIRECTORY = "ACTIVE_DIRECTORY", _("Active Directory")
    KEYCLOAK = "KEYCLOAK", _("Keycloak")


class IdentityProviderAccount(BaseModel):
    """External identity provider account linked to a User.

    A User can have multiple IdentityProviderAccounts (e.g., employee with AD
    can also have a citizen account via Gov IDP).

    The role field categorizes the identity provider by user role context,
    allowing permission checks to validate that the active identity matches
    the required role context.
    """

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="identity_accounts",
        verbose_name=_("User"),
    )
    provider = models.CharField(
        _("Provider"),
        max_length=50,
        choices=ProvidersChoices.choices,
        db_index=True,
    )

    external_user_id = models.CharField(
        _("External User ID"),
        max_length=255,
        help_text=_("User identifier from the provider"),
        db_index=True,
        blank=True,
    )
    # Context eligibility
    allows_citizen_context = models.BooleanField(default=True)
    allows_employee_context = models.BooleanField(default=False)
    metadata = models.JSONField(
        _("Metadata"),
        default=dict,
        blank=True,
        help_text=_("Additional provider-specific data"),
    )
    is_active = models.BooleanField(
        _("Is Active"),
        default=True,
        help_text=_("Whether this identity account is active"),
    )

    class Meta:
        """Meta options."""

        verbose_name = _("Identity Provider Account")
        verbose_name_plural = _("Identity Provider Accounts")
        ordering = ["-created_at"]
        unique_together = [
            ("provider", "external_user_id"),
        ]

    def __str__(self: "IdentityProviderAccount") -> str:
        """Return string representation."""
        return f"{self.get_provider_display()} - {self.external_user_id}"


class PublicCapabilitiesChoices(models.TextChoices):
    """Public capabilities choices."""

    RESEARCHER = "RESEARCHER", _("Researcher")


class PublicCapability(BaseModel):
    """Public capability model."""

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    capability_code = models.CharField(
        max_length=50,
        choices=PublicCapabilitiesChoices.choices,
    )
    verified = models.BooleanField(default=False)
    history = HistoricalRecords()

    class Meta:
        """Meta options."""

        unique_together = ("user", "capability_code")
        db_table = "identity_public_capability"


class Role(BaseModel):
    """Role model."""

    name = models.CharField(max_length=500, unique=True)
    name_ar = models.CharField(max_length=500, unique=True)
    description = models.TextField(blank=True)
    is_protected = models.BooleanField(default=False)
    is_liaison_officer = models.BooleanField(
        default=False,
        db_index=True,
        help_text=_(
            "If True, this role appears in the liaison-officer (ضابط ارتباط) picker.",
        ),
    )
    is_active = models.BooleanField(default=True)
    one_user_only = models.BooleanField(
        default=False,
        help_text="If True, this role can only be assigned to one user at a time",
    )
    history = HistoricalRecords()

    def __str__(self: "Role") -> str:
        """Return string representation."""
        return self.name


class Permission(BaseModel):
    """Permission model."""

    code = models.CharField(max_length=255, unique=True)
    description_ar = models.TextField()
    description_en = models.TextField()
    group_name_ar = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text=_("The Arabic name of the group that this permission belongs to"),
    )
    group_name_en = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        help_text=_("The English name of the group that this permission belongs to"),
    )

    def __str__(self: "Permission") -> str:
        """Return string representation."""
        return self.code


class UserRole(BaseModel):
    """User role model."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="user_roles")
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="role_users")
    history = HistoricalRecords()

    class Meta:
        """Meta options."""

        unique_together = ("user", "role")

    def __str__(self: "UserRole") -> str:
        """Return string representation."""
        return f"{self.user.full_name} - {self.role.name}"


class RolePermission(BaseModel):
    """Role permission model."""

    role = models.ForeignKey(
        Role,
        on_delete=models.CASCADE,
        related_name="role_permissions",
    )
    permission = models.ForeignKey(
        Permission,
        on_delete=models.CASCADE,
        related_name="permission_roles",
    )
    history = HistoricalRecords()

    class Meta:
        """Meta options."""

        unique_together = ("role", "permission")

    def __str__(self: "RolePermission") -> str:
        """Return string representation."""
        return f"{self.role.name} - {self.permission.code}"


class OTPVerificationPurposeChoices(models.TextChoices):
    """OTP verification purpose choices."""

    REGISTRATION = "REGISTRATION", _("Registration Verification")
    PASSWORD_RESET = "PASSWORD_RESET", _("Password Reset")
    LOGIN = "LOGIN", _("Login Verification")


class OTPVerification(BaseModel):
    """OTP verification codes for user email/SMS verification."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="otp_verifications",
        verbose_name=_("User"),
    )
    code_hash = models.CharField(
        _("Code Hash"),
        max_length=255,
        help_text=_("Hashed OTP code"),
    )
    purpose = models.CharField(
        _("Purpose"),
        max_length=50,
        choices=OTPVerificationPurposeChoices.choices,
        default=OTPVerificationPurposeChoices.REGISTRATION,
    )
    expires_at = models.DateTimeField(_("Expires At"))
    verified_at = models.DateTimeField(_("Verified At"), null=True, blank=True)
    attempts = models.IntegerField(_("Attempts"), default=0)
    max_attempts = models.IntegerField(_("Max Attempts"), default=5)

    class Meta:
        """Meta options."""

        verbose_name = _("OTP Verification")
        verbose_name_plural = _("OTP Verifications")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "purpose"]),
            models.Index(fields=["expires_at"]),
        ]

    def __str__(self: "OTPVerification") -> str:
        """Return string representation."""
        return f"{self.user.email} - {self.purpose}"

    @classmethod
    def generate_code(cls: type["OTPVerification"], length: int = 6) -> str:
        """Generate a random numeric OTP code."""
        return "".join(secrets.choice("0123456789") for _ in range(length))

    @classmethod
    def create_otp(
        cls: type["OTPVerification"],
        user: User,
        purpose: OTPVerificationPurposeChoices = OTPVerificationPurposeChoices.REGISTRATION,
        expires_in_minutes: int = 10,
    ) -> tuple["OTPVerification", str]:
        """Create a new OTP verification record."""
        code = cls.generate_code()
        code_hash = make_password(code)
        expires_at = timezone.now() + timezone.timedelta(minutes=expires_in_minutes)

        otp = cls.objects.create(
            user=user,
            code_hash=code_hash,
            purpose=purpose,
            expires_at=expires_at,
        )
        return otp, code

    def verify(self: "OTPVerification", code: str) -> bool:
        """Verify the provided code against this OTP."""
        if self.verified_at:
            return False  # Already verified

        if timezone.now() > self.expires_at:
            return False  # Expired

        if self.attempts >= self.max_attempts:
            return False  # Too many attempts

        self.attempts += 1
        self.save(update_fields=["attempts", "updated_at"])

        if check_password(code, self.code_hash):
            self.verified_at = timezone.now()
            self.save(update_fields=["verified_at", "updated_at"])
            return True
        return False

    def is_valid(self: "OTPVerification") -> bool:
        """Check if OTP is still valid (not expired, not verified, not exceeded attempts)."""
        if self.verified_at:
            return False
        if timezone.now() > self.expires_at:
            return False
        if self.attempts >= self.max_attempts:
            return False
        return True


class PasswordResetToken(BaseModel):
    """Password reset tokens for secure password reset flow."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="password_reset_tokens",
        verbose_name=_("User"),
    )
    token_hash = models.CharField(
        _("Token Hash"),
        max_length=255,
        help_text=_("Hashed password reset token"),
    )
    expires_at = models.DateTimeField(_("Expires At"))
    used_at = models.DateTimeField(_("Used At"), null=True, blank=True)

    class Meta:
        """Meta options."""

        verbose_name = _("Password Reset Token")
        verbose_name_plural = _("Password Reset Tokens")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user"]),
            models.Index(fields=["expires_at"]),
        ]

    def __str__(self: "PasswordResetToken") -> str:
        """Return string representation."""
        return f"PasswordResetToken<{self.user.email}>"

    @classmethod
    def create_token(
        cls: type["PasswordResetToken"],
        user: User,
        expires_in_minutes: int,
    ) -> tuple["PasswordResetToken", str]:
        """Create a new password reset token for the given user.

        Returns:
            Tuple of (token_instance, raw_token)
        """
        raw_token = secrets.token_urlsafe(32)
        token_hash = make_password(raw_token)
        expires_at = timezone.now() + timezone.timedelta(minutes=expires_in_minutes)

        token = cls.objects.create(
            user=user,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        return token, raw_token

    @classmethod
    def verify_token(
        cls: type["PasswordResetToken"],
        raw_token: str,
    ) -> "PasswordResetToken | None":
        """Verify a raw token and return the matching token instance if valid.

        Token is valid if:
        - Not expired
        - Not used
        - Hash matches the provided raw token
        """
        now = timezone.now()
        # Only consider non-expired, unused tokens
        candidates = cls.objects.filter(
            expires_at__gt=now,
            used_at__isnull=True,
        )

        for token in candidates:
            if check_password(raw_token, token.token_hash):
                return token

        return None

    def is_valid(self: "PasswordResetToken") -> bool:
        """Check if token is still valid (not expired and not used)."""
        if self.used_at:
            return False
        if timezone.now() > self.expires_at:
            return False
        return True
