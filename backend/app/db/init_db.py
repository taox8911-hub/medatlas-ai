"""Development helpers for database schema creation.

Production deployments use Alembic migrations.  For a zero-friction local
start with SQLite, the development environment creates the schema from the
SQLAlchemy metadata when it is missing.
"""

from __future__ import annotations

from sqlalchemy import inspect

from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import engine
from app.models import Base

logger = get_logger(__name__)


def is_schema_initialized() -> bool:
    inspector = inspect(engine)
    return "users" in inspector.get_table_names()


def init_development_schema() -> bool:
    if settings.environment == "production":
        return False
    if not settings.database_url.startswith("sqlite"):
        return False
    if is_schema_initialized():
        return False
    Base.metadata.create_all(engine)
    logger.info("Development schema created for SQLite database.")
    return True


def ensure_schema_ready() -> None:
    if is_schema_initialized():
        return
    if settings.environment == "production":
        raise RuntimeError(
            "Database schema is missing. Run 'alembic upgrade head' before starting the API."
        )
    raise RuntimeError(
        "Database schema is missing. Run 'python scripts/init_database.py' "
        "(or start with MEDATLAS_ENVIRONMENT=development for SQLite auto-creation)."
    )
