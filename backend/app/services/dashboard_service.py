from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.ecg import ECGRecordModel
from app.models.enums import ReviewStatus
from app.models.patient import Patient
from app.models.review import ReviewTask
from app.models.task import OCRTask
from app.models.temperature import TemperatureRecordModel
from app.services import system_service


def _counts(db: Session, column) -> dict[str, int]:  # type: ignore[no-untyped-def]
    rows = db.execute(select(column, func.count()).group_by(column)).all()
    return {str(value): int(count) for value, count in rows}


def dashboard_stats(db: Session) -> dict[str, Any]:
    documents_total = int(db.scalar(select(func.count()).select_from(Document)) or 0)
    tasks_total = int(db.scalar(select(func.count()).select_from(OCRTask)) or 0)
    ecg_total = int(db.scalar(select(func.count()).select_from(ECGRecordModel)) or 0)
    temperature_total = int(
        db.scalar(select(func.count()).select_from(TemperatureRecordModel)) or 0
    )
    patients_total = int(db.scalar(select(func.count()).select_from(Patient)) or 0)
    review_by_status = _counts(db, ReviewTask.status)
    return {
        "documents_total": documents_total,
        "documents_by_status": _counts(db, Document.status),
        "ocr_tasks_total": tasks_total,
        "ocr_tasks_by_status": _counts(db, OCRTask.status),
        "ecg_records_total": ecg_total,
        "ecg_records_by_status": _counts(db, ECGRecordModel.status),
        "temperature_records_total": temperature_total,
        "temperature_records_by_status": _counts(db, TemperatureRecordModel.status),
        "review_pending": review_by_status.get(ReviewStatus.PENDING.value, 0)
        + review_by_status.get(ReviewStatus.IN_REVIEW.value, 0),
        "review_approved": review_by_status.get(ReviewStatus.APPROVED.value, 0),
        "review_rejected": review_by_status.get(ReviewStatus.REJECTED.value, 0),
        "patients_total": patients_total,
        "gpu": system_service.gpu_status(),
        "services": system_service.services_status(db),
        "generated_at": datetime.now(timezone.utc),
    }
