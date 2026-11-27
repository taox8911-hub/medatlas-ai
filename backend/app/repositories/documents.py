from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.document import Document, DocumentPage
from app.models.enums import TaskStatus
from app.models.task import OCRTask


class DocumentRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, document_id: str) -> Document | None:
        return self.db.get(Document, document_id)

    def list_all(
        self, offset: int = 0, limit: int = 50, status: str | None = None
    ) -> list[Document]:
        stmt = select(Document).order_by(Document.created_at.desc())
        if status:
            stmt = stmt.where(Document.status == status)
        stmt = stmt.offset(offset).limit(limit)
        return list(self.db.scalars(stmt))

    def count(self, status: str | None = None) -> int:
        stmt = select(func.count()).select_from(Document)
        if status:
            stmt = stmt.where(Document.status == status)
        return int(self.db.scalar(stmt) or 0)

    def add(self, document: Document) -> Document:
        self.db.add(document)
        self.db.flush()
        return document

    def add_page(self, page: DocumentPage) -> DocumentPage:
        self.db.add(page)
        self.db.flush()
        return page

    def pages(self, document_id: str) -> list[DocumentPage]:
        return list(
            self.db.scalars(
                select(DocumentPage)
                .where(DocumentPage.document_id == document_id)
                .order_by(DocumentPage.page_number)
            )
        )

    def get_page(self, document_id: str, page_number: int) -> DocumentPage | None:
        return self.db.scalar(
            select(DocumentPage).where(
                DocumentPage.document_id == document_id,
                DocumentPage.page_number == page_number,
            )
        )

    def latest_task(self, document_id: str) -> OCRTask | None:
        return self.db.scalar(
            select(OCRTask)
            .where(OCRTask.document_id == document_id)
            .order_by(OCRTask.created_at.desc())
            .limit(1)
        )

    def latest_succeeded_task(self, document_id: str) -> OCRTask | None:
        return self.db.scalar(
            select(OCRTask)
            .where(
                OCRTask.document_id == document_id,
                OCRTask.status == TaskStatus.SUCCEEDED.value,
            )
            .order_by(OCRTask.created_at.desc())
            .limit(1)
        )

    def delete(self, document: Document) -> None:
        self.db.delete(document)
