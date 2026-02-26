from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        (
            "superset_integration",
            "0010_alter_dashboard_superset_dashboard_id_ar_and_more",
        ),
    ]

    operations = [
        migrations.RenameField(
            model_name="dashboard",
            old_name="embed_uuid",
            new_name="embed_uuid_en",
        ),
        migrations.AddField(
            model_name="dashboard",
            name="embed_uuid_ar",
            field=models.CharField(
                max_length=255,
                unique=False,
                blank=True,
                null=True,
                help_text="Superset embed UUID for embedding (Arabic)",
                verbose_name="Embed UUID (Arabic)",
            ),
        ),
    ]
