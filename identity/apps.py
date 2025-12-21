"""Identity app config."""

from django.apps import AppConfig


class IdentityConfig(AppConfig):
    """Identity app config."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "identity"

    def ready(self: "IdentityConfig") -> None:
        """Import signal handlers when app is ready."""
        import identity.signals  # noqa: F401
