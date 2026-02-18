"""User models for identity app."""

from typing import Any

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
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
            email = self.normalize_email(email)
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
    )
    full_name = models.CharField(_("Full name"), max_length=255)
    identity_number = models.CharField(
        _("Identity number"),
        max_length=255,
        null=True,
        blank=True,
    )

    # ---- Status & Governance ----
    is_active = models.BooleanField(
        _("Active"),
        default=True,
        help_text=_(
            "Designates whether this user should be treated as active. "
            "Unselect this instead of deleting accounts.",
        ),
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

    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    is_protected = models.BooleanField(default=False)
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
