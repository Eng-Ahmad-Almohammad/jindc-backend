#!/usr/bin/env sh

python manage.py migrate
python manage.py collectstatic --no-input
python -m django compilemessages

python -m gunicorn core.wsgi:application --timeout 172800 --bind 0.0.0.0:8000 --workers 4 --access-logfile - --error-logfile - --log-level debug