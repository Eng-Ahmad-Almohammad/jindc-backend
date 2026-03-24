"""Custom command to load fixture data with upsert behavior."""

import json
import logging
from typing import Any

from django.apps import apps
from django.core.management.commands.loaddata import Command as LoadDataCommand
from django.db import transaction

logger = logging.getLogger(__name__)


class Command(LoadDataCommand):
    """Extend loaddata command to upsert existing records."""

    help = (
        "Load fixtures with upsert behavior: create missing records and update "
        "existing ones by primary key."
    )

    def handle(
        self: "Command",
        *args: tuple[str, ...],
        **options: dict[str, Any],
    ) -> None:
        """Actual implementation for the command."""
        self.stdout.write(
            self.style.SUCCESS(
                "Using custom loaddata_safe command (upsert mode)...",
            ),
        )

        if not args:
            # If no files provided, call parent to show help/error
            return super().handle(*args, **options)

        created_count = 0
        updated_count = 0

        for file_name in args:
            with open(file_name, encoding="utf-8") as json_file:
                records = json.load(json_file)

            file_created = 0
            file_updated = 0

            with transaction.atomic():
                for record in records:
                    app_label, model_name = record["model"].split(".")
                    model_class = apps.get_model(
                        app_label=app_label,
                        model_name=model_name,
                    )

                    _, created = model_class.objects.update_or_create(
                        pk=record["pk"],
                        defaults=record.get("fields", {}),
                    )
                    if created:
                        file_created += 1
                    else:
                        file_updated += 1

            created_count += file_created
            updated_count += file_updated
            self.stdout.write(
                self.style.SUCCESS(
                    f"Processed {file_name}: created {file_created}, updated {file_updated}.",
                ),
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Done. Total created: {created_count}, total updated: {updated_count}.",
            ),
        )
