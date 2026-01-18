"""Search app config."""

from django.apps import AppConfig


class SearchConfig(AppConfig):
    """Search app config."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "search"

    def ready(self: "SearchConfig") -> None:
        """Register custom PostgreSQL lookups when app is ready."""
        from django.contrib.postgres.lookups import TrigramWordSimilar
        from django.db.models import CharField, TextField

        CharField.register_lookup(TrigramWordSimilar)
        TextField.register_lookup(TrigramWordSimilar)
