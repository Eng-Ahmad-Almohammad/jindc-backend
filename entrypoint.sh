#!/usr/bin/env sh

python manage.py migrate
python manage.py collectstatic --no-input
python -m django compilemessages

# Load fixtures using custom loaddata_safe command (automatically skips duplicates)
python manage.py loaddata_safe backfill/regions.json
python manage.py loaddata_safe backfill/gov.json
python manage.py loaddata_safe backfill/main-page.json
python manage.py loaddata_safe backfill/districts.json
python manage.py loaddata_safe backfill/roles.json
python manage.py loaddata_safe backfill/external-entity-excel-roles.json
python manage.py loaddata_safe backfill/permissions.json
python manage.py loaddata_safe backfill/role-permissions.json
python manage.py loaddata_safe backfill/feedback-categories.json
python manage.py loaddata_safe backfill/workflow.json
python manage.py loaddata_safe backfill/content-workflow-mappings.json
python manage.py loaddata_safe backfill/researcher-workflow.json
python manage.py loaddata_safe backfill/request-data-workflow.json
python manage.py loaddata_safe backfill/external-entity-excel-workflow.json

python -m gunicorn core.wsgi:application --timeout 172800 --bind 0.0.0.0:8000 --workers 4 --access-logfile - --error-logfile - --log-level debug --limit-request-line 8190 --limit-request-fields 200 --limit-request-field_size 32768