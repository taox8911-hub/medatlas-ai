from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import TaskStatus
from app.models.temperature import TemperatureCorrectionModel, TemperatureRecordModel


class TemperatureRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, record_id: str) -> TemperatureRecordModel | None:
        return self.db.get(TemperatureRecordModel, record_id)

    def add(self, record: TemperatureRecordModel) -> TemperatureRecordModel:
        self.db.add(record)
        self.db.flush()
        return record

    def list_for_document(self, document_id: str) -> list[TemperatureRecordModel]:
        return list(
            self.db.scalars(
                select(TemperatureRecordModel)
                .where(TemperatureRecordModel.document_id == document_id)
                .order_by(TemperatureRecordModel.created_at.desc())
            )
        )

    def list_all(
        self, offset: int = 0, limit: int = 50, status: str | None = None
    ) -> list[TemperatureRecordModel]:
        stmt = select(TemperatureRecordModel).order_by(TemperatureRecordModel.created_at.desc())
        if status:
            stmt = stmt.where(TemperatureRecordModel.status == status)
        return list(self.db.scalars(stmt.offset(offset).limit(limit)))

    def active_for_document(self, document_id: str) -> TemperatureRecordModel | None:
        return self.db.scalar(
            select(TemperatureRecordModel)
            .where(
                TemperatureRecordModel.document_id == document_id,
                TemperatureRecordModel.status.in_(
                    [TaskStatus.QUEUED.value, TaskStatus.RUNNING.value]
                ),
            )
            .limit(1)
        )

    def corrections(self, record_id: str) -> list[TemperatureCorrectionModel]:
        return list(
            self.db.scalars(
                select(TemperatureCorrectionModel)
                .where(TemperatureCorrectionModel.record_id == record_id)
                .order_by(TemperatureCorrectionModel.created_at)
            )
        )

    def add_correction(self, correction: TemperatureCorrectionModel) -> TemperatureCorrectionModel:
        self.db.add(correction)
        self.db.flush()
        return correction
