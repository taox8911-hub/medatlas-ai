from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.user import User
from app.schemas import DashboardStats
from app.security.deps import get_current_user
from app.services import dashboard_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStats)
def stats(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardStats:
    return DashboardStats.model_validate(dashboard_service.dashboard_stats(db))
