"""Abstract base models for the core Django project."""

import ulid
from django.db import models


def generate_ulid() -> str:
    """Generate a new ULID (Universally Unique Lexicographically Sortable Identifier)."""
    # We need this function as default value for id in the models
    # because Django will keep creating migrations file if we use ulid.new directly
    return str(ulid.new())


class BaseModel(models.Model):
    """Abstract base model with common metadata fields."""

    id = models.CharField(
        primary_key=True,
        max_length=26,
        default=generate_ulid,
        editable=False,
        unique=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        """Meta options for BaseModel."""

        abstract = True
