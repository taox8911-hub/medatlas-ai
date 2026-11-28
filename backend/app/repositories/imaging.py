from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.imaging import ImagingInferenceTask, ImagingInstance, ImagingSeries, ImagingStudy


class ImagingRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def study(self, study_id: str) -> ImagingStudy | None:
        return self.db.get(ImagingStudy, study_id)

    def study_by_uid(self, uid: str) -> ImagingStudy | None:
        return self.db.scalar(select(ImagingStudy).where(ImagingStudy.study_instance_uid == uid))

    def studies(self, offset: int = 0, limit: int = 50) -> list[ImagingStudy]:
        return list(
            self.db.scalars(
                select(ImagingStudy)
                .order_by(ImagingStudy.created_at.desc())
                .offset(offset)
                .limit(limit)
            )
        )

    def series(self, series_id: str) -> ImagingSeries | None:
        return self.db.get(ImagingSeries, series_id)

    def series_by_uid(self, uid: str) -> ImagingSeries | None:
        return self.db.scalar(select(ImagingSeries).where(ImagingSeries.series_instance_uid == uid))

    def series_for_study(self, study_id: str) -> list[ImagingSeries]:
        return list(
            self.db.scalars(
                select(ImagingSeries)
                .where(ImagingSeries.study_id == study_id)
                .order_by(ImagingSeries.series_number)
            )
        )

    def instance(self, instance_id: str) -> ImagingInstance | None:
        return self.db.get(ImagingInstance, instance_id)

    def instance_by_uid(self, uid: str) -> ImagingInstance | None:
        return self.db.scalar(
            select(ImagingInstance).where(ImagingInstance.sop_instance_uid == uid)
        )

    def instances_for_series(self, series_id: str) -> list[ImagingInstance]:
        return list(
            self.db.scalars(
                select(ImagingInstance)
                .where(ImagingInstance.series_id == series_id)
                .order_by(
                    ImagingInstance.instance_number.asc().nulls_last(),
                    ImagingInstance.created_at,
                )
            )
        )

    def instance_count_for_series(self, series_id: str) -> int:
        return int(
            self.db.scalar(
                select(func.count())
                .select_from(ImagingInstance)
                .where(ImagingInstance.series_id == series_id)
            )
            or 0
        )

    def add(self, value):  # type: ignore[no-untyped-def]
        self.db.add(value)
        self.db.flush()
        return value

    def inference_task(self, task_id: str) -> ImagingInferenceTask | None:
        return self.db.get(ImagingInferenceTask, task_id)

    def model(self, model_id: str):  # type: ignore[no-untyped-def]
        from app.models.system import ModelRegistry

        return self.db.get(ModelRegistry, model_id)

    def models(self) -> list:  # type: ignore[type-arg]
        from app.models.system import ModelRegistry

        return list(self.db.scalars(select(ModelRegistry).order_by(ModelRegistry.name)))
