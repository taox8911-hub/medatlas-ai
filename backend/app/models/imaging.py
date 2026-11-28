from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import TaskStatus
from app.models.user import new_uuid


class ImagingStudy(Base, TimestampMixin):
    __tablename__ = "imaging_studies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    patient_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("patients.id", ondelete="SET NULL"), index=True, nullable=True
    )
    study_instance_uid: Mapped[str] = mapped_column(
        String(128), unique=True, index=True, nullable=False
    )
    study_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    modality: Mapped[str | None] = mapped_column(String(32), nullable=True)
    patient_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    orthanc_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    series: Mapped[list[ImagingSeries]] = relationship(
        back_populates="study", cascade="all, delete-orphan", order_by="ImagingSeries.series_number"
    )


class ImagingSeries(Base, TimestampMixin):
    __tablename__ = "imaging_series"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    study_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("imaging_studies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    series_instance_uid: Mapped[str] = mapped_column(
        String(128), unique=True, index=True, nullable=False
    )
    series_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    modality: Mapped[str | None] = mapped_column(String(32), nullable=True)
    body_part: Mapped[str | None] = mapped_column(String(128), nullable=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    instance_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    study: Mapped[ImagingStudy] = relationship(back_populates="series")
    instances: Mapped[list[ImagingInstance]] = relationship(
        back_populates="series",
        cascade="all, delete-orphan",
        order_by="ImagingInstance.instance_number",
    )


class ImagingInstance(Base, TimestampMixin):
    __tablename__ = "imaging_instances"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    series_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("imaging_series.id", ondelete="CASCADE"), index=True, nullable=False
    )
    sop_instance_uid: Mapped[str] = mapped_column(
        String(128), unique=True, index=True, nullable=False
    )
    instance_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rows: Mapped[int | None] = mapped_column(Integer, nullable=True)
    columns: Mapped[int | None] = mapped_column(Integer, nullable=True)
    photometric_interpretation: Mapped[str | None] = mapped_column(String(64), nullable=True)
    bits_allocated: Mapped[int | None] = mapped_column(Integer, nullable=True)
    transfer_syntax_uid: Mapped[str | None] = mapped_column(String(128), nullable=True)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    anonymized: Mapped[bool] = mapped_column(default=True, nullable=False)
    orthanc_instance_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    warnings: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    series: Mapped[ImagingSeries] = relationship(back_populates="instances")


class ImagingInferenceTask(Base, TimestampMixin):
    __tablename__ = "imaging_inference_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    series_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("imaging_series.id", ondelete="CASCADE"), index=True, nullable=False
    )
    model_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("model_registry.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(24), nullable=False, default=TaskStatus.QUEUED.value, index=True
    )
    options: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
