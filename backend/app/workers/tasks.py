from __future__ import annotations

from app.services.ocr_service import execute_ocr_task
from app.workers.celery_app import celery_app


@celery_app.task(name="medatlas.ocr", bind=True)
def run_ocr_task(self, task_id: str) -> dict:  # type: ignore[no-untyped-def]
    """Celery entry point. Failures update the database task record explicitly."""
    execute_ocr_task(task_id)
    return {"task_id": task_id}


@celery_app.task(name="medatlas.ecg")
def run_ecg_task(task_id: str) -> dict:  # pragma: no cover - not implemented
    raise NotImplementedError(
        "ECG image pipeline is not implemented in this release; refusing to create a fake result."
    )


@celery_app.task(name="medatlas.chart")
def run_chart_task(task_id: str) -> dict:  # pragma: no cover - not implemented
    raise NotImplementedError(
        "Temperature chart pipeline is not implemented in this release; refusing to create a fake result."
    )


@celery_app.task(name="medatlas.imaging")
def run_imaging_task(task_id: str) -> dict:  # pragma: no cover - not implemented
    raise NotImplementedError(
        "Medical imaging inference is not implemented in this release; no model weights are bundled."
    )
