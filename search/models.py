"""Search models for semantic embedding storage."""

from django.db import models
from django.utils.translation import gettext_lazy as _
from pgvector.django import VectorField

from core.models import BaseModel

# Dimension for the default model (intfloat/multilingual-e5-small).
# Changing this constant requires a new migration and a full re-index.
EMBEDDING_DIMENSION = 384


class SearchEmbedding(BaseModel):
    """Stores sentence-level embeddings for hybrid semantic + lexical search.

    One row per (provider, object_id, language) triplet.  When a new version of
    a content object is published the old row is kept for audit history but
    ``is_latest_published`` is set to False so the search read-path ignores it.

    Lifecycle flags
    ---------------
    is_active           – False when the content is archived/unpublished.
    is_latest_published – False for superseded versions; True only for the
                          current published version that search should surface.
    """

    provider = models.CharField(
        _("Provider"),
        max_length=50,
        db_index=True,
        help_text=_("Search provider name, e.g. content_nodes, datasets."),
    )
    object_id = models.CharField(
        _("Object ID"),
        max_length=26,
        help_text=_("ULID primary key of the indexed object."),
    )
    language = models.CharField(
        _("Language"),
        max_length=10,
        default="multi",
        help_text=_(
            "Language code for this embedding.  'multi' for multilingual models.",
        ),
    )
    text_hash = models.CharField(
        _("Text hash"),
        max_length=64,
        blank=True,
        help_text=_("SHA-256 of the indexed text; used for change-detection."),
    )
    embedding = VectorField(
        dimensions=EMBEDDING_DIMENSION,
        help_text=_("Dense vector embedding produced by the configured model."),
    )
    is_active = models.BooleanField(
        _("Active"),
        default=True,
        db_index=True,
        help_text=_("False when the content object is archived or unpublished."),
    )
    is_latest_published = models.BooleanField(
        _("Latest published"),
        default=True,
        db_index=True,
        help_text=_(
            "True for the current published version; False for superseded versions.",
        ),
    )

    class Meta:
        """Meta options."""

        app_label = "search"
        verbose_name = _("Search Embedding")
        verbose_name_plural = _("Search Embeddings")
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "object_id", "language"],
                name="search_embedding_provider_object_language_unique",
            ),
        ]
        indexes = [
            models.Index(
                fields=["provider", "is_latest_published", "is_active"],
                name="srch_emb_pub_act_idx",
            ),
        ]

    def __str__(self: "SearchEmbedding") -> str:
        """Human-readable representation."""
        return f"SearchEmbedding({self.provider}/{self.object_id}/{self.language})"
