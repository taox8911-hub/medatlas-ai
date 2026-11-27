from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import ReviewStatus
from app.models.user import new_uuid


class ReviewTask(Base, TimestampMixin):
    __tablename__ = "review_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    document_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ocr_task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ocr_tasks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default=ReviewStatus.PENDING.value, index=True
    )
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    assigned_to: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decided_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    revisions: Mapped[list[FieldRevision]] = relationship(
        back_populates="review_task", cascade="all, delete-orphan"
    )


class FieldRevision(Base, TimestampMixin):
    """Human correction. Original OCR values are never overwritten in place."""

    __tablename__ = "field_revisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    review_task_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("review_tasks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    result_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("ocr_results.id", ondelete="CASCADE"), index=True, nullable=False
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    block_id: Mapped[str] = mapped_column(String(64), nullable=False)
    field_path: Mapped[str] = mapped_column(String(128), nullable=False, default="text")
    original_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    revised_value: Mapped[str | None] = mapped_column(Text, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    revised_by: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    algorithm_version: Mapped[str | None] = mapped_column(String(64), nullable=True)

    review_task: Mapped[ReviewTask] = relationship(back_populates="revisions")
