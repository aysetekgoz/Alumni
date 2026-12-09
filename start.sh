#!/bin/sh
set -e

echo "[start.sh] Running database migrations (alembic upgrade head)..."
alembic upgrade head

if [ -n "${ADMIN_EMAIL:-}" ] && [ -n "${ADMIN_PASSWORD:-}" ]; then
    echo "[start.sh] Ensuring bootstrap admin user exists..."
    python -m database.create_admin
fi

echo "[start.sh] Starting Uvicorn on 0.0.0.0:${PORT:-8000}..."
exec uvicorn main:app \
    --host 0.0.0.0 \
    --port "${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-1}" \
    --proxy-headers \
    --forwarded-allow-ips="*"
