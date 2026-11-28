from __future__ import annotations

import hashlib
import uuid
from io import BytesIO
from pathlib import Path
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.models.enums import AuditAction, ModelStatus, TaskStatus
from app.models.imaging import ImagingInferenceTask, ImagingInstance, ImagingSeries, ImagingStudy
from app.models.system import ModelRegistry
from app.models.user import User
from app.repositories.imaging import ImagingRepository
from app.repositories.patients import PatientRepository
from app.services import audit_service
from app.storage import get_storage
from modules.common import CorruptInputError
from modules.medical_imaging.dicom import anonymize_dataset, read_dicom
from modules.medical_imaging.monai_adapter import ModelSpec, runtime_status
from modules.medical_imaging.orthanc import OrthancClient, OrthancConfig, OrthancError
from modules.medical_imaging.preview import render_preview

logger = get_logger(__name__)


def _orthanc_client() -> OrthancClient | None:
    if not settings.orthanc_enabled:
        return None
    return OrthancClient(
        OrthancConfig(
            base_url=settings.orthanc_url,
            username=settings.orthanc_username or None,
            password=settings.orthanc_password or None,
        )
    )


def orthanc_status() -> dict[str, Any]:
    if not settings.orthanc_enabled:
        return {
            "configured": False,
            "enabled": False,
            "available": None,
            "url": settings.orthanc_url,
            "error": "Orthanc integration is disabled. Set MEDATLAS_ORTHANC_ENABLED=true.",
        }
    client = _orthanc_client()
    assert client is not None
    try:
        status = client.health()
        return {
            "configured": True,
            "enabled": True,
            "available": True,
            "url": settings.orthanc_url,
            "system": status.get("system"),
            "error": None,
        }
    except OrthancError as exc:
        return {
            "configured": True,
            "enabled": True,
            "available": False,
            "url": settings.orthanc_url,
            "error": str(exc),
        }
    finally:
        client.close()


def viewer_url(study: ImagingStudy) -> str | None:
    if not settings.ohif_base_url:
        return None
    base = settings.ohif_base_url.rstrip("/")
    return f"{base}/viewer?StudyInstanceUIDs={study.study_instance_uid}"


def ingest_dicom(
    db: Session,
    *,
    data: bytes,
    filename: str,
    user: User,
    patient_id: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the {settings.max_upload_mb} MB upload limit.",
        )
    if patient_id and PatientRepository(db).get(patient_id) is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    try:
        metadata, dataset = read_dicom(data)
    except CorruptInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not metadata.integrity.get("valid"):
        raise HTTPException(
            status_code=422,
            detail={
                "message": "DICOM integrity check failed.",
                "integrity": metadata.integrity,
            },
        )
    if (
        not metadata.study_instance_uid
        or not metadata.series_instance_uid
        or not metadata.sop_instance_uid
    ):
        raise HTTPException(
            status_code=422, detail="DICOM Study/Series/SOP Instance UID is missing."
        )

    repo = ImagingRepository(db)
    existing = repo.instance_by_uid(metadata.sop_instance_uid)
    if existing is not None:
        series = repo.series(existing.series_id)
        study = repo.study(series.study_id) if series else None
        if series is None or study is None:
            raise HTTPException(
                status_code=409, detail="DICOM instance references missing parents."
            )
        return {
            "study": study,
            "series": series,
            "instance": existing,
            "created": False,
            "warnings": ["Duplicate SOP Instance UID; existing object returned."],
        }

    warnings: list[str] = []
    anonymize_dataset(dataset)
    buffer = BytesIO()
    try:
        dataset.save_as(buffer, enforce_file_format=True)
    except Exception as exc:
        raise HTTPException(
            status_code=422, detail=f"Anonymized DICOM could not be encoded: {exc}"
        ) from exc
    stored_bytes = buffer.getvalue()

    study = repo.study_by_uid(metadata.study_instance_uid)
    if study is None:
        study = repo.add(
            ImagingStudy(
                patient_id=patient_id,
                study_instance_uid=metadata.study_instance_uid,
                study_date=metadata.study_date,
                description=str(getattr(dataset, "StudyDescription", "") or "") or None,
                modality=metadata.modality,
                patient_hash=metadata.patient_id_hash,
                created_by=user.id,
            )
        )
    series = repo.series_by_uid(metadata.series_instance_uid)
    if series is None:
        series = repo.add(
            ImagingSeries(
                study_id=study.id,
                series_instance_uid=metadata.series_instance_uid,
                series_number=metadata.series_number,
                modality=metadata.modality,
                body_part=str(getattr(dataset, "BodyPartExamined", "") or "") or None,
                description=str(getattr(dataset, "SeriesDescription", "") or "") or None,
                instance_count=0,
            )
        )
    instance_id = str(uuid.uuid4())
    key = f"imaging/studies/{study.id}/series/{series.id}/instances/{instance_id}.dcm"
    try:
        get_storage().put_bytes(key, stored_bytes, "application/dicom")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"DICOM storage failed: {exc}") from exc

    instance = repo.add(
        ImagingInstance(
            id=instance_id,
            series_id=series.id,
            sop_instance_uid=metadata.sop_instance_uid,
            instance_number=metadata.instance_number,
            rows=metadata.rows,
            columns=metadata.columns,
            photometric_interpretation=metadata.photometric_interpretation,
            bits_allocated=metadata.bits_allocated,
            transfer_syntax_uid=metadata.transfer_syntax_uid,
            storage_key=key,
            size_bytes=len(stored_bytes),
            sha256=hashlib.sha256(stored_bytes).hexdigest(),
            anonymized=True,
            metadata_json=metadata.to_dict(),
            warnings=[],
        )
    )
    series.instance_count = repo.instance_count_for_series(series.id)
    client = _orthanc_client()
    if client is not None:
        try:
            uploaded = client.upload_instance(stored_bytes)
            instance.orthanc_instance_id = uploaded.get("ID")
            study.orthanc_id = study.orthanc_id or uploaded.get("ParentStudy")
            if not instance.orthanc_instance_id:
                warnings.append("Orthanc accepted the upload but did not return an instance ID.")
        except OrthancError as exc:
            warnings.append(f"Orthanc upload failed; local copy retained: {exc}")
            logger.warning("Orthanc upload failed for DICOM instance: %s", exc)
        finally:
            client.close()
    instance.warnings = warnings
    audit_service.record(
        db,
        action=AuditAction.DICOM_UPLOADED,
        actor=user,
        entity_type="imaging_instance",
        entity_id=instance.id,
        detail={
            "study_instance_uid": study.study_instance_uid,
            "series_instance_uid": series.series_instance_uid,
            "sop_instance_uid": instance.sop_instance_uid,
            "modality": metadata.modality,
            "anonymized": True,
            "orthanc_uploaded": bool(instance.orthanc_instance_id),
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(study)
    db.refresh(series)
    db.refresh(instance)
    return {
        "study": study,
        "series": series,
        "instance": instance,
        "created": True,
        "warnings": warnings,
    }


def study_detail(db: Session, study: ImagingStudy) -> dict[str, Any]:
    repo = ImagingRepository(db)
    series = repo.series_for_study(study.id)
    return {
        "id": study.id,
        "patient_id": study.patient_id,
        "study_instance_uid": study.study_instance_uid,
        "study_date": study.study_date,
        "description": study.description,
        "modality": study.modality,
        "patient_hash": study.patient_hash,
        "orthanc_id": study.orthanc_id,
        "created_by": study.created_by,
        "created_at": study.created_at,
        "series": [
            {
                "id": item.id,
                "study_id": item.study_id,
                "series_instance_uid": item.series_instance_uid,
                "series_number": item.series_number,
                "modality": item.modality,
                "body_part": item.body_part,
                "description": item.description,
                "instance_count": item.instance_count,
                "created_at": item.created_at,
            }
            for item in series
        ],
        "viewer_url": viewer_url(study),
    }


def instance_preview(db: Session, instance: ImagingInstance) -> tuple[bytes, dict[str, Any]]:
    try:
        data = get_storage().get_bytes(instance.storage_key)
        return render_preview(data)
    except CorruptInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"DICOM preview unavailable: {exc}") from exc


def register_model(db: Session, payload: dict[str, Any], *, user: User) -> ModelRegistry:
    existing = db.query(ModelRegistry).filter(ModelRegistry.name == payload["name"]).first()
    if existing is not None:
        raise HTTPException(status_code=409, detail="A model with this name is already registered.")
    metadata = dict(payload.get("metadata") or {})
    if payload.get("weight_path"):
        metadata["weight_path"] = payload["weight_path"]
    model = ModelRegistry(
        name=payload["name"],
        task_type=payload["task_type"],
        framework=payload.get("framework") or "monai",
        version=payload.get("version"),
        source_url=payload.get("source_url"),
        license=payload.get("license"),
        checksum=payload.get("checksum"),
        status=ModelStatus.REGISTERED.value,
        description=payload.get("description"),
        model_metadata=metadata,
    )
    db.add(model)
    db.flush()
    audit_service.record(
        db,
        action=AuditAction.IMAGING_MODEL_REGISTERED,
        actor=user,
        entity_type="model_registry",
        entity_id=model.id,
        detail={"name": model.name, "task_type": model.task_type, "framework": model.framework},
    )
    db.commit()
    db.refresh(model)
    return model


def model_runtime(model: ModelRegistry) -> dict[str, Any]:
    weight_path = (model.model_metadata or {}).get("weight_path")
    return {
        "model_id": model.id,
        "weights_configured": bool(weight_path),
        "weights_present": bool(weight_path and Path(weight_path).is_file()),
        "runtime": runtime_status(),
    }


def create_inference_task(
    db: Session,
    *,
    series_id: str,
    model_id: str,
    options: dict[str, Any],
    user: User,
    ip_address: str | None = None,
) -> ImagingInferenceTask:
    series = ImagingRepository(db).series(series_id)
    if series is None:
        raise HTTPException(status_code=404, detail="Imaging series not found.")
    model = ImagingRepository(db).model(model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found in the registry.")
    weight_path = (model.model_metadata or {}).get("weight_path")
    runtime = runtime_status()
    adapter = (model.model_metadata or {}).get("adapter")
    if adapter != "torchscript_2d":
        raise HTTPException(
            status_code=409,
            detail=(
                f"Model '{model.name}' has no supported adapter. Register model metadata "
                "with adapter='torchscript_2d' (a TorchScript segmentation module)."
            ),
        )
    if not weight_path or not Path(weight_path).is_file():
        raise HTTPException(
            status_code=409,
            detail=(
                f"Model '{model.name}' has no weights available. Register a weight path and place "
                "the file under the configured model directory; weights are never downloaded "
                "automatically."
            ),
        )
    if settings.task_dispatcher == "local" and not runtime["torch"]:
        raise HTTPException(
            status_code=409,
            detail="Local inference dispatcher requires PyTorch in the API environment.",
        )
    task = ImagingInferenceTask(
        series_id=series.id,
        model_id=model.id,
        status=TaskStatus.QUEUED.value,
        options=options,
        created_by=user.id,
    )
    db.add(task)
    audit_service.record(
        db,
        action=AuditAction.IMAGING_INFERENCE_REQUESTED,
        actor=user,
        entity_type="imaging_inference_task",
        entity_id=task.id,
        detail={"series_id": series.id, "model_id": model.id, "adapter": adapter},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(task)
    try:
        from app.services.dispatch import get_dispatcher

        get_dispatcher().dispatch_imaging(task.id)
    except Exception as exc:
        task.status = TaskStatus.FAILED.value
        task.error_message = f"Inference dispatch failed: {exc}"
        db.commit()
        raise HTTPException(status_code=503, detail=task.error_message) from exc
    return task


def model_spec(model: ModelRegistry) -> ModelSpec:
    return ModelSpec(
        name=model.name,
        task_type=model.task_type,
        version=model.version or "unknown",
        framework=model.framework or "monai",
        weight_path=(model.model_metadata or {}).get("weight_path"),
        license=model.license,
        source_url=model.source_url,
        metadata=model.model_metadata or {},
    )
