# Generated migration to enable pg_trgm extension

from django.contrib.postgres.operations import CreateExtension
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = []

    operations = [
        # Enable pg_trgm extension for trigram similarity search
        # This extension is required for TrigramSimilarity queries
        CreateExtension("pg_trgm"),
    ]
