#!/usr/bin/env bash
set -o errexit
set -o nounset
set -o pipefail

if [ -d "antenv" ]; then
    source antenv/bin/activate
fi

export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-sistema_viajes.settings.produccion}"

exec gunicorn \
    --chdir sistema_viajes \
    sistema_viajes.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-3}" \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
