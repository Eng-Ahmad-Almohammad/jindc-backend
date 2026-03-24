"""Custom command to load fixture data with upsert behavior."""

import json
import logging
from typing import Any

from django.apps import apps
from django.core.exceptions import FieldDoesNotExist
from django.core.management.commands.loaddata import Command as LoadDataCommand
from django.db import transaction

logger = logging.getLogger(__name__)


class Command(LoadDataCommand):
    """Extend loaddata command to upsert existing records."""

    help = (
        "Load fixtures with upsert behavior: create missing records and update "
        "existing ones by primary key."
    )

    def _prepare_fields(
        self: "Command",
        model_class: type,
        raw_fields: dict[str, Any],
    ) -> tuple[dict[str, Any], dict[str, list[Any]]]:
        """Normalize fixture fields for update_or_create.

        - Converts FK/O2O values from `<field>: <pk>` to `<field>_id: <pk>`.
        - Splits M2M values so they can be set after object save.
        """
        defaults: dict[str, Any] = {}
        many_to_many_values: dict[str, list[Any]] = {}

        for field_name, value in raw_fields.items():
            try:
                field = model_class._meta.get_field(field_name)
            except FieldDoesNotExist:
                defaults[field_name] = value
                continue

            if field.many_to_many:
                many_to_many_values[field_name] = value or []
                continue

            if field.is_relation and (field.many_to_one or field.one_to_one):
                defaults[f"{field_name}_id"] = value
                continue

            defaults[field_name] = value

        return defaults, many_to_many_values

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
                    defaults, many_to_many_values = self._prepare_fields(
                        model_class=model_class,
                        raw_fields=record.get("fields", {}),
                    )

                    instance, created = model_class.objects.update_or_create(
                        pk=record["pk"],
                        defaults=defaults,
                    )

                    for field_name, values in many_to_many_values.items():
                        getattr(instance, field_name).set(values)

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
