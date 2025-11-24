python manage.py loaddata content/fixtures/initial_content.json
python manage.py loaddata backfill/kpis-main-page.json
python manage.py loaddata backfill/kpis-governorate.json
python manage.py loaddata backfill/kpis-topic.json
python manage.py loaddata backfill/kpis-section.json
DJANGO_SUPERUSER_PASSWORD=admin python manage.py createsuperuser --noinput --username admin --email admin@example.com || echo "Superuser already exists or creation failed"