# PostgreSQL

The Compose stack uses `postgres:16-alpine` with user/database `medatlas`.

- Migrations: the API container runs `alembic upgrade head` on start.
- Development may use SQLite instead; production should use PostgreSQL.
- Backup: `pg_dump -U medatlas medatlas > backup.sql`.
- Restore into an empty database before starting the API.

Schema changes must go through Alembic; do not edit production tables by hand.
