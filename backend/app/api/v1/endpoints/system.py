from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import __version__
from app.core.config import settings
from app.db.session import get_db
from app.models.audit import AuditLog
from app.models.enums import Role
from app.models.user import User
from app.schemas import AuditLogOut, FeatureStatus, SystemInfo
from app.security.deps import require_roles
from app.services import feature_service, system_service

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/info", response_model=SystemInfo)
def system_info(
    _: User = Depends(require_roles(Role.ADMIN, Role.RESEARCHER, Role.REVIEWER, Role.VIEWER)),
    db: Session = Depends(get_db),
) -> SystemInfo:
    env = system_service.system_environment()
    gpu = system_service.gpu_status()
    ocr = system_service.ocr_engine_status()
    return SystemInfo(
        app_name=settings.app_name,
        version=__version__,
        environment=settings.environment,
        python_version=env["python_version"],
        platform=env["platform"],
        database=settings.database_url.split("://")[0],
        storage_backend=settings.storage_backend,
        task_dispatcher=settings.task_dispatcher,
        gpu=gpu,
        ocr=ocr,
        features=feature_service.feature_statuses(),
        generated_at=datetime.now(timezone.utc),
    )


@router.get("/features", response_model=list[FeatureStatus])
def features(
    _: User = Depends(require_roles(Role.ADMIN, Role.RESEARCHER, Role.REVIEWER, Role.VIEWER)),
) -> list[FeatureStatus]:
    return feature_service.feature_statuses()


@router.get("/gpu")
def gpu(
    _: User = Depends(require_roles(Role.ADMIN, Role.RESEARCHER, Role.REVIEWER, Role.VIEWER)),
) -> dict:
    return system_service.gpu_status()


@router.get("/audit-logs", response_model=list[AuditLogOut])
def audit_logs(
    limit: int = 100,
    _: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
) -> list[AuditLogOut]:
    limit = max(1, min(limit, 500))
    rows = db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)).all()
    return [AuditLogOut.model_validate(row) for row in rows]
