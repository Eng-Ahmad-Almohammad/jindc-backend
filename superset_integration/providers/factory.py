"""Provider service factory."""

from __future__ import annotations

from django.utils.translation import gettext_lazy as _
from rest_framework.exceptions import ValidationError

from .base import BaseProviderService
from .flourish import FlourishProviderService
from .superset import SupersetProviderService

_REGISTRY: dict[str, type[BaseProviderService]] = {
    "superset": SupersetProviderService,
    "flourish": FlourishProviderService,
}


class ProviderServiceFactory:
    """Returns the appropriate provider service for a given provider key."""

    @staticmethod
    def get_service(provider: str) -> BaseProviderService:
        """Return an instantiated service for *provider*, or raise ``ValidationError``."""
        service_class = _REGISTRY.get(provider)
        if service_class is None:
            raise ValidationError(
                {
                    "provider": [
                        _(
                            "Unsupported provider '%(provider)s'.  Supported values: %(choices)s.",
                        )
                        % {
                            "provider": provider,
                            "choices": ", ".join(sorted(_REGISTRY.keys())),
                        },
                    ],
                },
            )
        return service_class()
