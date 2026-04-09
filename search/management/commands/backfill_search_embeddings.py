"""Management command: backfill semantic embeddings for published content.

Usage
-----
# Backfill all providers
python manage.py backfill_search_embeddings

# Backfill a specific provider
python manage.py backfill_search_embeddings --provider content_nodes

# Dry run (shows what would be indexed without writing anything)
python manage.py backfill_search_embeddings --dry-run

# Custom batch size
python manage.py backfill_search_embeddings --batch-size 50

The command iterates over the *latest published* versions for each provider
(using ``get_latest_published_versions``) and calls ``index_content_object``
for each one.  Rows that already have an up-to-date embedding (matching
text hash) are skipped automatically by the indexing layer.
"""

from __future__ import annotations

import logging
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

logger = logging.getLogger(__name__)

ALL_PROVIDERS = [
    "content_nodes",
    "datasets",
    "dashboards",
    "kpis",
    "kpi_with_trends",
]

# Maps provider -> (app_label, model_name, select_related_fields)
PROVIDER_MODEL_INFO: dict[str, tuple[str, str, list[str]]] = {
    "content_nodes": ("content", "ContentNode", ["parent"]),
    "datasets": ("superset_integration", "Dataset", ["node", "node__parent"]),
    "dashboards": ("superset_integration", "Dashboard", []),
    "kpis": ("kpi", "KPI", []),
    "kpi_with_trends": ("kpi", "KPIWithTrends", []),
}


class Command(BaseCommand):
    """Backfill semantic search embeddings for all published content objects."""

    help = (
        "Compute and store semantic embeddings for published content objects. "
        "Requires SEARCH_SEMANTIC_ENABLED=True and the pgvector extension."
    )

    def add_arguments(self: "Command", parser: Any) -> None:
        """Register CLI arguments."""
        parser.add_argument(
            "--provider",
            choices=ALL_PROVIDERS,
            default=None,
            help=("Backfill only this provider.  Omit to backfill all providers."),
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=100,
            dest="batch_size",
            help="Number of objects to process per batch (default: 100).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            default=False,
            dest="dry_run",
            help="Print what would be indexed without writing to the database.",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            default=False,
            help=(
                "Re-index even when an up-to-date embedding already exists.  "
                "Useful after changing the embedding model."
            ),
        )

    def handle(self: "Command", *args: Any, **options: Any) -> None:
        """Entry point."""
        from django.conf import settings

        if connection.vendor != "postgresql":
            raise CommandError(
                "Semantic search requires PostgreSQL.  "
                f"Current DB engine: {connection.vendor}",
            )

        if not getattr(settings, "SEARCH_SEMANTIC_ENABLED", False):
            self.stdout.write(
                self.style.WARNING(
                    "SEARCH_SEMANTIC_ENABLED is False.  "
                    "Set it to True before running this command, or the "
                    "search read path will not use the embeddings.",
                ),
            )

        providers = [options["provider"]] if options["provider"] else ALL_PROVIDERS
        dry_run: bool = options["dry_run"]
        batch_size: int = options["batch_size"]
        force: bool = options["force"]

        if dry_run:
            self.stdout.write(self.style.NOTICE("DRY RUN – no writes will occur.\n"))

        total_indexed = 0
        total_skipped = 0
        total_errors = 0

        for provider in providers:
            indexed, skipped, errors = self._backfill_provider(
                provider=provider,
                batch_size=batch_size,
                dry_run=dry_run,
                force=force,
            )
            total_indexed += indexed
            total_skipped += skipped
            total_errors += errors

        self.stdout.write(
            self.style.SUCCESS(
                f"\nBackfill complete: "
                f"indexed={total_indexed}, skipped={total_skipped}, errors={total_errors}",
            ),
        )

    def _should_skip(
        self: "Command",
        provider: str,
        object_id: str,
        text: str,
        force: bool,
    ) -> bool:
        """Return True when an up-to-date embedding already exists and force=False."""
        if force:
            return False
        from search.indexing import _compute_text_hash
        from search.models import SearchEmbedding

        h = _compute_text_hash(text)
        return SearchEmbedding.objects.filter(
            provider=provider,
            object_id=object_id,
            language="multi",
            text_hash=h,
            is_latest_published=True,
        ).exists()

    def _index_single(
        self: "Command",
        provider: str,
        object_id: str,
        text: str,
        dry_run: bool,
    ) -> str:
        """Compute/store one embedding and return its status."""
        if dry_run:
            self.stdout.write(f"  [DRY RUN] Would index {provider}/{object_id}")
            return "indexed"
        from search.indexing import index_content_object

        return index_content_object(
            provider=provider,
            object_id=object_id,
            previous_object_id=None,
        )

    def _process_batch(
        self: "Command",
        batch: list[Any],
        provider: str,
        builder: Any,
        dry_run: bool,
        force: bool,
    ) -> tuple[int, int, int]:
        """Process a batch of objects.  Returns (indexed, skipped, errors)."""
        idx = sk = err = 0
        for obj in batch:
            object_id = str(obj.id)
            try:
                text = builder(obj)
                if not text.strip():
                    sk += 1
                    continue
                if self._should_skip(provider, object_id, text, force):
                    sk += 1
                    continue
                status = self._index_single(provider, object_id, text, dry_run)
                if status == "indexed":
                    idx += 1
                elif status == "skipped":
                    sk += 1
                else:
                    err += 1
            except Exception:
                logger.exception(
                    "Error indexing %s/%s during backfill.",
                    provider,
                    object_id,
                )
                self.stderr.write(
                    f"  ERROR indexing {provider}/{object_id} – see logs.",
                )
                err += 1
        return idx, sk, err

    def _backfill_provider(
        self: "Command",
        provider: str,
        batch_size: int,
        dry_run: bool,
        force: bool,
    ) -> tuple[int, int, int]:
        """Backfill a single provider.  Returns (indexed, skipped, errors)."""
        from django.apps import apps

        from search.indexing import TEXT_BUILDERS
        from workflow.utils import get_latest_published_versions

        self.stdout.write(f"\n[{provider}] Starting backfill …")

        app_label, model_name, select_fields = PROVIDER_MODEL_INFO[provider]
        model_class = apps.get_model(app_label, model_name)
        builder = TEXT_BUILDERS[provider]

        base_qs = model_class.objects.all()
        published_qs = get_latest_published_versions(model_class, base_qs)
        if select_fields:
            published_qs = published_qs.select_related(*select_fields)

        total = published_qs.count()
        self.stdout.write(f"[{provider}] Found {total} published object(s).")

        indexed = skipped = errors = 0
        batch: list[Any] = []

        for obj in published_qs.iterator(chunk_size=batch_size):
            batch.append(obj)
            if len(batch) >= batch_size:
                bi, bs, be = self._process_batch(
                    batch,
                    provider,
                    builder,
                    dry_run,
                    force,
                )
                indexed += bi
                skipped += bs
                errors += be
                batch = []
                self.stdout.write(
                    f"[{provider}] Progress: indexed={indexed}, "
                    f"skipped={skipped}, errors={errors} / {total}",
                )

        if batch:
            bi, bs, be = self._process_batch(batch, provider, builder, dry_run, force)
            indexed += bi
            skipped += bs
            errors += be

        self.stdout.write(
            self.style.SUCCESS(
                f"[{provider}] Done: indexed={indexed}, "
                f"skipped={skipped}, errors={errors}",
            ),
        )
        return indexed, skipped, errors
