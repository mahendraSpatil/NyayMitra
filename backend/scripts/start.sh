#!/bin/sh
# Container entry point (Dockerfile CMD): migrate, create the demo accounts
# once if SEED_PASSWORD is set (seed.py skips what already exists), serve.
# PORT: Render and similar hosts tell the app which port to listen on.
set -e
alembic upgrade head
if [ -n "$SEED_PASSWORD" ]; then
  python scripts/seed.py > /dev/null
  echo "demo accounts ready"
fi
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips='*'
