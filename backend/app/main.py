from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app import __version__
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import configure_logging, get_logger
from app.db.init_db import init_development_schema, is_schema_initialized
from app.db.session import SessionLocal, engine
from app.services import auth_service
from app.services.ocr_service import recover_interrupted_tasks
from app.storage import get_storage, probe_storage

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings.validate_runtime()
    init_development_schema()
    if is_schema_initialized():
        try:
            recovered = recover_interrupted_tasks()
            if recovered:
                logger.warning("Marked %d interrupted OCR task(s) as failed.", recovered)
        except Exception as exc:  # pragma: no cover - startup diagnostics
            logger.error("Task recovery failed: %s", exc)
        if settings.bootstrap_admin_password:
            db = SessionLocal()
            try:
                created = auth_service.bootstrap_admin(
                    db,
                    settings.bootstrap_admin_username,
                    settings.bootstrap_admin_password,
                    settings.bootstrap_admin_email,
                )
                if created:
                    logger.warning(
                        "Bootstrap admin '%s' created. Change the password after first login.",
                        settings.bootstrap_admin_username,
                    )
            finally:
                db.close()
    else:
        logger.error("Database schema is not initialised. Run: python scripts/init_database.py")
    get_storage()
    logger.info("%s v%s starting in %s mode.", settings.app_name, __version__, settings.environment)
    yield


app = FastAPI(
    title=f"{settings.app_name} API",
    description=(
        "Medical Document Intelligence & Imaging Platform. Research and engineering "
        "platform; outputs are auxiliary and require human review."
    ),
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.middleware("http")
async def security_headers(request, call_next):  # type: ignore[no-untyped-def]
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


@app.get("/health", tags=["health"])
def health() -> dict:
    return {"status": "ok", "app": settings.app_name, "version": __version__}


@app.get("/health/ready", tags=["health"])
def readiness() -> JSONResponse:
    checks: dict[str, dict[str, Any]] = {}
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        checks["database"] = {"ok": True}
    except Exception as exc:
        checks["database"] = {"ok": False, "error": str(exc)}
    try:
        storage_status = probe_storage()
        checks["storage"] = storage_status
    except Exception as exc:
        checks["storage"] = {"ok": False, "error": str(exc)}
    ok = all(bool(item.get("ok")) for item in checks.values())
    return JSONResponse(
        status_code=200 if ok else 503,
        content={"ready": ok, "checks": checks, "version": __version__},
    )
