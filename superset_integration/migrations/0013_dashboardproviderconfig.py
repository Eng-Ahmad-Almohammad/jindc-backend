"""Migration: add DashboardProviderConfig model."""

import django.db.models.deletion
from django.db import migrations, models

import core.models


class Migration(migrations.Migration):
    """Add DashboardProviderConfig model."""

    dependencies = [
        ("superset_integration", "0012_alter_dashboard_embed_uuid_en"),
    ]

    operations = [
        migrations.CreateModel(
            name="DashboardProviderConfig",
            fields=[
                (
                    "id",
                    models.CharField(
                        default=core.models.generate_ulid,
                        editable=False,
                        max_length=26,
                        primary_key=True,
                        serialize=False,
                        unique=True,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "provider",
                    models.CharField(
                        choices=[
                            ("superset", "Superset"),
                            ("flourish", "Flourish"),
                            ("metabase", "Metabase"),
                            ("power_bi", "Power BI"),
                        ],
                        max_length=20,
                        verbose_name="Provider",
                    ),
                ),
                (
                    "language",
                    models.CharField(
                        default="multi",
                        help_text="Language code: 'en', 'ar', or 'multi' for language-neutral embeds.",
                        max_length=10,
                        verbose_name="Language",
                    ),
                ),
                (
                    "embed_type",
                    models.CharField(
                        choices=[
                            ("script", "Script Embed"),
                            ("iframe", "iFrame Embed"),
                            ("token", "Token-based Embed"),
                        ],
                        max_length=20,
                        verbose_name="Embed Type",
                    ),
                ),
                (
                    "external_id",
                    models.CharField(
                        blank=True,
                        help_text="Provider-specific identifier (e.g. Superset integer dashboard ID).",
                        max_length=255,
                        null=True,
                        verbose_name="External ID",
                    ),
                ),
                (
                    "embed_payload",
                    models.JSONField(
                        blank=True,
                        default=dict,
                        help_text=(
                            "Provider-specific embed data.  "
                            "Superset: {'embed_uuid': '...'}. "
                            "Flourish: {'html': '<div ...>...</div><script ...>'}. "
                            "Metabase/PowerBI: {'embed_url': '...', 'token': '...'}."
                        ),
                        verbose_name="Embed Payload",
                    ),
                ),
                (
                    "is_active",
                    models.BooleanField(
                        default=True,
                        verbose_name="Active",
                    ),
                ),
                (
                    "dashboard",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="provider_configs",
                        to="superset_integration.dashboard",
                        verbose_name="Dashboard",
                    ),
                ),
            ],
            options={
                "verbose_name": "Dashboard Provider Config",
                "verbose_name_plural": "Dashboard Provider Configs",
            },
        ),
        migrations.AddIndex(
            model_name="dashboardproviderconfig",
            index=models.Index(
                fields=["provider", "is_active"],
                name="dpc_provider_active_idx",
            ),
        ),
        migrations.AddIndex(
            model_name="dashboardproviderconfig",
            index=models.Index(
                fields=["dashboard", "is_active"],
                name="dpc_dashboard_active_idx",
            ),
        ),
        migrations.AddConstraint(
            model_name="dashboardproviderconfig",
            constraint=models.UniqueConstraint(
                condition=models.Q(is_active=True),
                fields=("dashboard", "provider", "language"),
                name="unique_active_dashboard_provider_language",
            ),
        ),
    ]
