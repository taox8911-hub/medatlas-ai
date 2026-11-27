# Redis

Used as the Celery broker (DB 0) and result backend (DB 1) in Compose.

- Pinned to `redis:7.2-alpine` for its BSD-3-Clause license.
- Not required for local development with `MEDATLAS_TASK_DISPATCHER=local`.
- Inspect queues: `docker compose exec redis redis-cli -n 0 keys 'celery*'`.
- Persistence uses AOF in Compose; adjust for production durability requirements.
