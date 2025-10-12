"""Abstract base models for the core Django project."""

from django.db import models
from ulid import ULID
from ulid_django.models import ULIDField


class BaseModel(models.Model):
    """Abstract base model with common metadata fields."""

    id = ULIDField(primary_key=True, default=ULID)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        """Meta options for BaseModel."""

        abstract = True
