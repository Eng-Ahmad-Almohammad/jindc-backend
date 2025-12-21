"""Custom command to load data as fixture without duplicates."""

import json
import logging
import os
from typing import Any

from django.apps import apps
from django.core.management.commands.loaddata import Command as LoadDataCommand

logger = logging.getLogger(__name__)


def should_add_record(record: dict[str, Any]) -> bool:
    """Check if the record is in the db."""
    arr = record["model"].split(".")
    model_class = apps.get_model(app_label=arr[0], model_name=arr[1])
    return not model_class.objects.filter(
        id=record["pk"],
    ).exists()


class Command(LoadDataCommand):
    """Extend loaddata command to skip records that already exist."""

    help = "Load fixtures while skipping records that already exist in the database (based on primary key)."

    def handle(
        self: "Command",
        *args: tuple[str, ...],
        **options: dict[str, Any],
    ) -> None:
        """Actual implementation for the command."""
        self.stdout.write(
            self.style.SUCCESS(
                "🔒 Using custom loaddata_safe command (skips duplicates)...",
            ),
        )

        if not args:
            # If no files provided, call parent to show help/error
            return super().handle(*args, **options)

        temp_files = []

        try:
            filtered_args = []
            for file_name in args:
                # Read the original JSON file
                with open(file_name, encoding="utf-8") as json_file:
                    json_list = json.load(json_file)

                # Filter out records that already exist
                json_list_filtered = list(filter(should_add_record, json_list))

                if not json_list_filtered:
                    self.stdout.write(
                        self.style.WARNING(
                            f"All records in {file_name} already exist. Skipping...",
                        ),
                    )
                    continue

                # Write the updated JSON file
                file_dir_and_name, file_ext = os.path.splitext(file_name)
                file_name_temp = f"{file_dir_and_name}_temp{file_ext}"

                with open(file_name_temp, "w", encoding="utf-8") as json_file_temp:
                    json.dump(
                        json_list_filtered,
                        json_file_temp,
                        indent=2,
                        ensure_ascii=False,
                    )

                temp_files.append(file_name_temp)
                filtered_args.append(file_name_temp)

                self.stdout.write(
                    self.style.SUCCESS(
                        f"Filtered {file_name}: {len(json_list_filtered)} new records "
                        f"(skipped {len(json_list) - len(json_list_filtered)} existing).",
                    ),
                )

            if filtered_args:
                # Call parent loaddata command with filtered files
                super().handle(*filtered_args, **options)
            else:
                self.stdout.write(
                    self.style.WARNING("No new records to load from any file."),
                )

        finally:
            # Clean up temp files
            for temp_file in temp_files:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
