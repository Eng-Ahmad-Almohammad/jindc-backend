"""Data migration: backfill DashboardProviderConfig rows from legacy Superset fields.

For every existing Dashboard that has a superset_dashboard_id_en (or _ar) set,
create a DashboardProviderConfig row so the new provider-agnostic API can serve
those dashboards without data loss.
"""

from typing import Any

from django.db import migrations

import core.models


def backfill_superset_provider_configs(apps: Any, schema_editor: Any) -> None:
    """Create DashboardProviderConfig rows from legacy embed_uuid / superset_dashboard_id fields."""
    Dashboard = apps.get_model("superset_integration", "Dashboard")
    DashboardProviderConfig = apps.get_model(
        "superset_integration",
        "DashboardProviderConfig",
    )

    configs_to_create = []

    for dashboard in Dashboard.objects.all():
        # English Superset config
        if dashboard.superset_dashboard_id_en:
            embed_payload_en: dict[str, str] = {}
            if dashboard.embed_uuid_en:
                embed_payload_en["embed_uuid"] = dashboard.embed_uuid_en

            configs_to_create.append(
                DashboardProviderConfig(
                    id=core.models.generate_ulid(),
                    dashboard=dashboard,
                    provider="superset",
                    language="en",
                    embed_type="token",
                    external_id=str(dashboard.superset_dashboard_id_en),
                    embed_payload=embed_payload_en,
                    is_active=True,
                )
            )

        # Arabic Superset config (only when different from English)
        if dashboard.superset_dashboard_id_ar and (
            dashboard.superset_dashboard_id_ar != dashboard.superset_dashboard_id_en
        ):
            embed_payload_ar: dict[str, str] = {}
            if dashboard.embed_uuid_ar:
                embed_payload_ar["embed_uuid"] = dashboard.embed_uuid_ar

            configs_to_create.append(
                DashboardProviderConfig(
                    id=core.models.generate_ulid(),
                    dashboard=dashboard,
                    provider="superset",
                    language="ar",
                    embed_type="token",
                    external_id=str(dashboard.superset_dashboard_id_ar),
                    embed_payload=embed_payload_ar,
                    is_active=True,
                )
            )
        elif (
            dashboard.superset_dashboard_id_ar
            and dashboard.superset_dashboard_id_ar == dashboard.superset_dashboard_id_en
            and dashboard.embed_uuid_ar
            and dashboard.embed_uuid_ar != dashboard.embed_uuid_en
        ):
            # Same Superset ID but different embed UUID for Arabic — create AR row
            configs_to_create.append(
                DashboardProviderConfig(
                    id=core.models.generate_ulid(),
                    dashboard=dashboard,
                    provider="superset",
                    language="ar",
                    embed_type="token",
                    external_id=str(dashboard.superset_dashboard_id_ar),
                    embed_payload={"embed_uuid": dashboard.embed_uuid_ar},
                    is_active=True,
                )
            )

    if configs_to_create:
        DashboardProviderConfig.objects.bulk_create(
            configs_to_create,
            ignore_conflicts=True,
        )


def reverse_backfill(apps: Any, schema_editor: Any) -> None:
    """Remove backfilled DashboardProviderConfig rows (reverse migration)."""
    DashboardProviderConfig = apps.get_model(
        "superset_integration",
        "DashboardProviderConfig",
    )
    DashboardProviderConfig.objects.filter(provider="superset").delete()


class Migration(migrations.Migration):
    """Backfill DashboardProviderConfig from legacy Superset embed fields."""

    dependencies = [
        ("superset_integration", "0013_dashboardproviderconfig"),
    ]

    operations = [
        migrations.RunPython(
            backfill_superset_provider_configs,
            reverse_code=reverse_backfill,
        ),
    ]
