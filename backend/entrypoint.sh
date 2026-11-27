#!/bin/sh
set -eu

# Apply migrations before serving. The API is the only service that migrates;
# workers wait for the API health check in docker-compose.
alembic upgrade head

exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers
