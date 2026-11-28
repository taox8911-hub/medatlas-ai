from __future__ import annotations

from app.services.ocr_service import execute_ocr_task
from app.workers.celery_app import celery_app


@celery_app.task(name="medatlas.ocr", bind=True)
def run_ocr_task(self, task_id: str) -> dict:  # type: ignore[no-untyped-def]
    """Celery entry point. Failures update the database task record explicitly."""
    execute_ocr_task(task_id)
    return {"task_id": task_id}


@celery_app.task(name="medatlas.ocr.health")
def ocr_worker_health() -> dict:
    """Report the OCR worker's real runtime and ONNX Runtime providers."""
    from app.core.config import settings
    from app.services.system_service import nvidia_smi_info
    from modules.ocr.engines import create_engine

    gpu = nvidia_smi_info()
    try:
        import onnxruntime as ort

        ort_version = getattr(ort, "__version__", None)
    except Exception:  # pragma: no cover - dependency guard
        ort_version = None
    try:
        engine = create_engine(settings.ocr_engine, settings.ocr_device)
        health = engine.health_check()
        return {
            "available": health.available,
            "engine": health.engine,
            "version": health.version,
            "device": health.device,
            "details": health.details,
            "source": "worker",
            "gpu": gpu,
            "onnxruntime_version": ort_version,
        }
    except Exception as exc:
        return {
            "available": False,
            "engine": settings.ocr_engine,
            "version": None,
            "device": "unknown",
            "details": {"error": str(exc)},
            "source": "worker",
            "gpu": gpu,
            "onnxruntime_version": ort_version,
        }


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
