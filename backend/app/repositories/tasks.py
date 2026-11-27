from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import TaskStatus
from app.models.task import OCRResult, OCRTask


class TaskRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, task_id: str) -> OCRTask | None:
        return self.db.get(OCRTask, task_id)

    def list_all(
        self,
        offset: int = 0,
        limit: int = 50,
        status: str | None = None,
        document_id: str | None = None,
    ) -> list[OCRTask]:
        stmt = select(OCRTask).order_by(OCRTask.created_at.desc())
        if status:
            stmt = stmt.where(OCRTask.status == status)
        if document_id:
            stmt = stmt.where(OCRTask.document_id == document_id)
        stmt = stmt.offset(offset).limit(limit)
        return list(self.db.scalars(stmt))

    def count(self, status: str | None = None) -> int:
        stmt = select(func.count()).select_from(OCRTask)
        if status:
            stmt = stmt.where(OCRTask.status == status)
        return int(self.db.scalar(stmt) or 0)

    def add(self, task: OCRTask) -> OCRTask:
        self.db.add(task)
        self.db.flush()
        return task

    def results(self, task_id: str) -> list[OCRResult]:
        return list(
            self.db.scalars(
                select(OCRResult)
                .where(OCRResult.task_id == task_id)
                .order_by(OCRResult.page_number)
            )
        )

    def result(self, result_id: str) -> OCRResult | None:
        return self.db.get(OCRResult, result_id)

    def active_for_document(self, document_id: str) -> OCRTask | None:
        return self.db.scalar(
            select(OCRTask)
            .where(
                OCRTask.document_id == document_id,
                OCRTask.status.in_([TaskStatus.QUEUED.value, TaskStatus.RUNNING.value]),
            )
            .limit(1)
        )

    def add_result(self, result: OCRResult) -> OCRResult:
        self.db.add(result)
        self.db.flush()
        return result
