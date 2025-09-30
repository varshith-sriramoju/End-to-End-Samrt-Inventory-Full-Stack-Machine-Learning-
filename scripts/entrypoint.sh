#!/usr/bin/env bash
set -euo pipefail

APP_ENV="${APP_ENV:-dev}"
# Default internal bind host should be 0.0.0.0 so container is reachable externally.
# External access is still via mapped port on host (e.g. localhost:3001)
APP_HOST="${APP_HOST:-0.0.0.0}"
APP_PORT="${APP_PORT:-3001}"
SEED_SAMPLE_DATA="${SEED_SAMPLE_DATA:-true}"

echo "[entrypoint] Environment: $APP_ENV (host=${APP_HOST} port=${APP_PORT})"

if [ "$APP_ENV" = "prod" ]; then
  echo "[entrypoint] Applying migrations (prod)"
  python manage.py migrate --noinput || true
  echo "[entrypoint] Collecting static files (prod)"
  python manage.py collectstatic --noinput
  echo "[entrypoint] Starting gunicorn"
  exec gunicorn smartinventory.wsgi:application --bind "${APP_HOST}:${APP_PORT}" --workers "${GUNICORN_WORKERS:-3}" --timeout "${GUNICORN_TIMEOUT:-120}"
else
  echo "[entrypoint] makemigrations (dev)"
  python manage.py makemigrations || true
  echo "[entrypoint] migrate (dev)"
  python manage.py migrate --noinput || true
  echo "[entrypoint] collectstatic (dev)"
  python manage.py collectstatic --noinput || true
  if [ "$SEED_SAMPLE_DATA" = "true" ]; then
    if [ -f scripts/generate_sample_data.py ]; then
      echo "[entrypoint] Seeding sample data"
      python scripts/generate_sample_data.py || echo "[entrypoint] Sample data script failed (continuing)"
    else
      echo "[entrypoint] Skipping sample data (script missing)"
    fi
  fi
  echo "[entrypoint] Starting Django runserver on ${APP_HOST}:${APP_PORT}"
  exec python manage.py runserver "${APP_HOST}:${APP_PORT}"
fi
