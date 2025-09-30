#!/usr/bin/env bash
set -euo pipefail

ROLE="${1:-worker}"
APP_ENV="${APP_ENV:-dev}"
LOGLEVEL="${CELERY_LOGLEVEL:-info}"

# Ensure migrations run first (idempotent)
python manage.py migrate --noinput || true

if [ "$ROLE" = "beat" ]; then
  echo "[celery-entrypoint] Starting Celery Beat"
  exec celery -A smartinventory beat --loglevel="$LOGLEVEL"
else
  echo "[celery-entrypoint] Starting Celery Worker"
  exec celery -A smartinventory worker --loglevel="$LOGLEVEL" -O fair
fi
