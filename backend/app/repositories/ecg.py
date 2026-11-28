from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ecg import ECGRecordModel
from app.models.enums import TaskStatus


class ECGRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, record_id: str) -> ECGRecordModel | None:
        return self.db.get(ECGRecordModel, record_id)

    def add(self, record: ECGRecordModel) -> ECGRecordModel:
        self.db.add(record)
        self.db.flush()
        return record

    def list_for_document(self, document_id: str) -> list[ECGRecordModel]:
        return list(
            self.db.scalars(
                select(ECGRecordModel)
                .where(ECGRecordModel.document_id == document_id)
                .order_by(ECGRecordModel.created_at.desc())
            )
        )

    def list(
        self, offset: int = 0, limit: int = 50, status: str | None = None
    ) -> list[ECGRecordModel]:
        stmt = select(ECGRecordModel).order_by(ECGRecordModel.created_at.desc())
        if status:
            stmt = stmt.where(ECGRecordModel.status == status)
        return list(self.db.scalars(stmt.offset(offset).limit(limit)))

    def count(self, status: str | None = None) -> int:
        stmt = select(func.count()).select_from(ECGRecordModel)
        if status:
            stmt = stmt.where(ECGRecordModel.status == status)
        return int(self.db.scalar(stmt) or 0)

    def active_for_document(self, document_id: str) -> ECGRecordModel | None:
        return self.db.scalar(
            select(ECGRecordModel)
            .where(
                ECGRecordModel.document_id == document_id,
                ECGRecordModel.status.in_([TaskStatus.QUEUED.value, TaskStatus.RUNNING.value]),
            )
            .limit(1)
        )
