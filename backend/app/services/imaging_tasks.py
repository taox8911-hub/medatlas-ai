"""Imaging inference task execution.

This module is imported by the optional torch worker, so it must not depend on
FastAPI or any API-only package. Model weights are supplied by the operator;
nothing is downloaded here.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.enums import AuditAction, TaskStatus
from app.models.imaging import ImagingInferenceTask
from app.repositories.imaging import ImagingRepository
from app.services import audit_service
from app.storage import get_storage
from modules.medical_imaging.inference import load_series_volume, run_torchscript_segmentation

logger = get_logger(__name__)


def execute_imaging_inference(task_id: str) -> None:
    db = SessionLocal()
    try:
        repo = ImagingRepository(db)
        task = repo.inference_task(task_id)
        if task is None:
            logger.warning("Imaging inference task %s no longer exists.", task_id)
            return
        series = repo.series(task.series_id)
        model = repo.model(task.model_id) if task.model_id else None
        if series is None or model is None:
            _fail_inference(db, task, "Imaging series or model no longer exists.")
            return
        instances = repo.instances_for_series(series.id)
        if not instances:
            _fail_inference(db, task, "Imaging series has no instances.")
            return
        task.status = TaskStatus.RUNNING.value
        db.commit()
        storage = get_storage()
        try:
            descriptors = [
                {"id": instance.id, "data": storage.get_bytes(instance.storage_key)}
                for instance in instances
            ]
            volume = load_series_volume(descriptors)
            options = task.options or {}
            metadata = model.model_metadata or {}
            input_size = options.get("input_size") or metadata.get("input_size") or [256, 256]
            device = str(options.get("device") or "auto")
            if not settings.gpu_enabled:
                # Compose CPU profiles set this so a stray CUDA request cannot
                # pull the imaging worker onto the GPU.
                device = "cpu"
            output = run_torchscript_segmentation(
                volume,
                weight_path=str(metadata.get("weight_path") or ""),
                input_size=(int(input_size[0]), int(input_size[1])),
                threshold=float(options.get("threshold", metadata.get("threshold", 0.5))),
                apply_sigmoid=bool(
                    options.get("apply_sigmoid", metadata.get("apply_sigmoid", True))
                ),
                device=device,
                batch_size=int(options.get("batch_size") or settings.gpu_batch_size),
                empty_cache=bool(options.get("empty_cache", settings.gpu_empty_cache)),
            )
            mask_key = f"imaging/inference/{task.id}/mask.npz"
            overlay_key = f"imaging/inference/{task.id}/overlay.png"
            storage.put_bytes(mask_key, output.mask_npz, "application/octet-stream")
            storage.put_bytes(overlay_key, output.overlay_png, "image/png")
            task.result = {
                **output.metadata,
                "mask_key": mask_key,
                "overlay_key": overlay_key,
                "series_id": series.id,
                "model_id": model.id,
                "series_instance_uid": series.series_instance_uid,
            }
            task.status = TaskStatus.SUCCEEDED.value
            task.error_message = None
            audit_service.record(
                db,
                action=AuditAction.IMAGING_INFERENCE_FINISHED,
                entity_type="imaging_inference_task",
                entity_id=task.id,
                detail={
                    "series_id": series.id,
                    "model_id": model.id,
                    "positive_fraction": output.metadata["positive_fraction"],
                    "slices": output.metadata["slices"],
                },
            )
            db.commit()
            logger.info(
                "Imaging inference %s succeeded (%d slices).", task.id, output.metadata["slices"]
            )
        except Exception as exc:
            db.rollback()
            _fail_inference(db, task, f"Inference failed: {exc}")
            logger.warning("Imaging inference %s failed: %s", task.id, exc)
    finally:
        db.close()


def _fail_inference(db: Session, task: ImagingInferenceTask | None, message: str) -> None:
    if task is None:
        return
    task = db.get(ImagingInferenceTask, task.id)
    if task is None:
        return
    task.status = TaskStatus.FAILED.value
    task.error_message = message[:4000]
    audit_service.record(
        db,
        action=AuditAction.IMAGING_INFERENCE_FINISHED,
        entity_type="imaging_inference_task",
        entity_id=task.id,
        detail={"status": "failed", "error": message[:500]},
    )
    db.commit()
