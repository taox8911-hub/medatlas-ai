#!/bin/sh
set -eu

# Worker services pass a Celery command; run it without starting the API.
if [ "$#" -gt 0 ]; then
  exec "$@"
fi

# Apply migrations before serving. The API is the only service that migrates;
# workers wait for the API health check in docker-compose.
alembic upgrade head

exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers
