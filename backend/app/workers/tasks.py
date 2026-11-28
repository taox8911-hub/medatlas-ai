from __future__ import annotations

from app.workers.celery_app import celery_app


@celery_app.task(name="medatlas.ocr", bind=True)
def run_ocr_task(self, task_id: str) -> dict:  # type: ignore[no-untyped-def]
    """Celery entry point. Failures update the database task record explicitly."""
    from app.services.ocr_service import execute_ocr_task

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


@celery_app.task(name="medatlas.torch.health")
def torch_worker_health() -> dict:
    """Report the imaging worker's real torch/CUDA runtime.

    The API image is CPU-only, so torching probing there would always report
    "not installed". The optional torch worker is the only process that imports
    PyTorch; ask it directly.
    """
    from modules.medical_imaging.monai_adapter import runtime_status

    status = runtime_status()
    device_count = 0
    device_name = None
    compute_capability = None
    if status.get("cuda_available"):
        try:
            import torch

            device_count = int(torch.cuda.device_count())
            if device_count:
                device_name = torch.cuda.get_device_name(0)
                major, minor = torch.cuda.get_device_capability(0)
                compute_capability = f"{major}.{minor}"
        except Exception:  # pragma: no cover - runtime probe guard
            device_count = 0
    return {
        "installed": bool(status.get("torch")),
        "version": status.get("torch_version"),
        "cuda_available": bool(status.get("cuda_available")),
        "device_count": device_count,
        "device_name": device_name,
        "compute_capability": compute_capability,
        "monai": bool(status.get("monai")),
        "monai_version": status.get("monai_version"),
        "source": "worker",
    }


@celery_app.task(name="medatlas.ecg")
def run_ecg_task(record_id: str) -> dict:
    from app.services.ecg_service import execute_ecg_record

    execute_ecg_record(record_id)
    return {"record_id": record_id}


@celery_app.task(name="medatlas.chart")
def run_chart_task(record_id: str) -> dict:
    from app.services.temperature_service import execute_temperature_record

    execute_temperature_record(record_id)
    return {"record_id": record_id}


@celery_app.task(name="medatlas.imaging")
def run_imaging_task(task_id: str) -> dict:
    from app.services.imaging_tasks import execute_imaging_inference

    execute_imaging_inference(task_id)
    return {"task_id": task_id}
