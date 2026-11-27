from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.review import FieldRevision, ReviewTask


class ReviewRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, review_id: str) -> ReviewTask | None:
        return self.db.get(ReviewTask, review_id)

    def get_by_document(self, document_id: str) -> ReviewTask | None:
        return self.db.scalar(
            select(ReviewTask)
            .where(ReviewTask.document_id == document_id)
            .order_by(ReviewTask.created_at.desc())
            .limit(1)
        )

    def list_all(
        self, offset: int = 0, limit: int = 50, status: str | None = None
    ) -> list[ReviewTask]:
        stmt = select(ReviewTask).order_by(ReviewTask.priority.desc(), ReviewTask.created_at.desc())
        if status:
            stmt = stmt.where(ReviewTask.status == status)
        stmt = stmt.offset(offset).limit(limit)
        return list(self.db.scalars(stmt))

    def count(self, status: str | None = None) -> int:
        stmt = select(func.count()).select_from(ReviewTask)
        if status:
            stmt = stmt.where(ReviewTask.status == status)
        return int(self.db.scalar(stmt) or 0)

    def add(self, review: ReviewTask) -> ReviewTask:
        self.db.add(review)
        self.db.flush()
        return review

    def revisions(self, review_id: str) -> list[FieldRevision]:
        return list(
            self.db.scalars(
                select(FieldRevision)
                .where(FieldRevision.review_task_id == review_id)
                .order_by(FieldRevision.created_at)
            )
        )

    def add_revision(self, revision: FieldRevision) -> FieldRevision:
        self.db.add(revision)
        self.db.flush()
        return revision
