from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.models.enums import TaskStatus
from app.models.user import new_uuid


class TemperatureRecordModel(Base, TimestampMixin):
    __tablename__ = "temperature_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    document_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    page_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default=TaskStatus.QUEUED.value, index=True
    )
    options: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    report: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    measurement_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    series_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    engine: Mapped[str] = mapped_column(String(64), nullable=False, default="rapidocr")
    algorithm_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class TemperatureCorrectionModel(Base, TimestampMixin):
    __tablename__ = "temperature_corrections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    record_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("temperature_records.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    series: Mapped[str] = mapped_column(String(32), nullable=False)
    point_index: Mapped[int] = mapped_column(Integer, nullable=False)
    timestamp: Mapped[str | None] = mapped_column(String(64), nullable=True)
    original_value: Mapped[float] = mapped_column(Float, nullable=False)
    revised_value: Mapped[float] = mapped_column(Float, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    corrected_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
