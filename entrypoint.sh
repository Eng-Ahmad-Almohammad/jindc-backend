#!/usr/bin/env sh

python manage.py migrate
python manage.py collectstatic --no-input
python -m django compilemessages

if ! python manage.py shell -c "from content.models import Governorate; print(Governorate.objects.exists())" | grep "True"; then
    python manage.py loaddata backfill/gov.json
fi

if ! python manage.py shell -c "from content.models import MainPage; print(MainPage.objects.exists())" | grep "True"; then
    python manage.py loaddata backfill/main-page.json
fi

if ! python manage.py shell -c "from content.models import District; print(District.objects.exists())" | grep "True"; then
    python manage.py loaddata backfill/districts.json
fi

if ! python manage.py shell -c "from content.models import Region; print(Region.objects.exists())" | grep "True"; then
    python manage.py loaddata backfill/regions.json
fi

python -m gunicorn core.wsgi:application --timeout 172800 --bind 0.0.0.0:8000 --workers 4 --access-logfile - --error-logfile - --log-level debug