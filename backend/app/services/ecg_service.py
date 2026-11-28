from __future__ import annotations

import io
import json
from datetime import datetime, timezone

import numpy as np
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.document import Document
from app.models.ecg import ECGRecordModel
from app.models.enums import AuditAction, TaskStatus
from app.models.user import User
from app.repositories.documents import DocumentRepository
from app.repositories.ecg import ECGRepository
from app.services import audit_service
from app.services.dispatch import get_dispatcher
from app.storage import get_storage
from modules.common import MedAtlasModuleError
from modules.medical_chart.ecg import analyze_ecg_document
from modules.medical_chart.ecg.pipeline import ECGAnalysisOptions
from modules.ocr.engines import create_engine

logger = get_logger(__name__)

ECG_DISCLAIMER = (
    "ECG digitisation output is an auxiliary research result. Measurements are "
    "algorithmic estimates from the image, not a clinical diagnosis, and must be "
    "reviewed by a qualified clinician."
)


def create_ecg_record(
    db: Session,
    document: Document,
    *,
    page_number: int,
    options: dict,
    user: User,
    ip_address: str | None = None,
) -> ECGRecordModel:
    repo = ECGRepository(db)
    if repo.active_for_document(document.id) is not None:
        raise HTTPException(
            status_code=409,
            detail="An ECG analysis is already queued or running for this document.",
        )
    if DocumentRepository(db).get_page(document.id, page_number) is None:
        raise HTTPException(status_code=404, detail="Requested document page not found.")
    record = ECGRecordModel(
        document_id=document.id,
        page_number=page_number,
        status=TaskStatus.QUEUED.value,
        options=options,
        engine=settings.ocr_engine,
        created_by=user.id,
    )
    repo.add(record)
    audit_service.record(
        db,
        action=AuditAction.ECG_TASK_CREATED,
        actor=user,
        entity_type="ecg_record",
        entity_id=record.id,
        detail={"document_id": document.id, "page_number": page_number, "options": options},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(record)
    try:
        get_dispatcher().dispatch_ecg(record.id)
    except Exception as exc:
        record.status = TaskStatus.FAILED.value
        record.error_message = f"ECG task dispatch failed: {exc}"
        record.finished_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(status_code=503, detail=record.error_message) from exc
    return record


def execute_ecg_record(record_id: str) -> None:
    db = SessionLocal()
    try:
        record = ECGRepository(db).get(record_id)
        if record is None:
            logger.warning("ECG record %s no longer exists.", record_id)
            return
        if record.status == TaskStatus.CANCELLED.value:
            return
        document = db.get(Document, record.document_id)
        if document is None:
            _fail(db, record, "Source document no longer exists.")
            return
        page = DocumentRepository(db).get_page(document.id, record.page_number)
        if page is None:
            _fail(db, record, "Document page no longer exists.")
            return

        record.status = TaskStatus.RUNNING.value
        record.started_at = datetime.now(timezone.utc)
        record.error_message = None
        db.commit()

        storage = get_storage()
        image_bytes = storage.get_bytes(page.image_storage_key)
        options = record.options or {}
        analysis_options = ECGAnalysisOptions(
            paper_speed_mm_s=options.get("paper_speed_mm_s"),
            gain_mm_mv=options.get("gain_mm_mv"),
            small_grid_px=options.get("small_grid_px"),
            allow_uncorrected=bool(options.get("allow_uncorrected", True)),
        )
        engine = create_engine(settings.ocr_engine, settings.ocr_device)
        ecg = analyze_ecg_document(
            image_bytes,
            source_document_id=document.id,
            page_number=record.page_number,
            options=analysis_options,
            ocr_engine=engine,
        )
        report = ecg.to_dict()
        # Ensure the JSON column never contains numpy scalar types.
        report = json.loads(json.dumps(report, ensure_ascii=False, default=_json_default))
        record.report = report
        record.leads_count = len(ecg.leads)
        record.heart_rate_bpm = ecg.measurements.heart_rate_bpm
        record.algorithm_version = str(
            ecg.processing_metadata.get("algorithm", "ecg_image_pipeline_v1")
        )
        record.status = TaskStatus.SUCCEEDED.value
        record.finished_at = datetime.now(timezone.utc)
        audit_service.record(
            db,
            action=AuditAction.ECG_TASK_FINISHED,
            entity_type="ecg_record",
            entity_id=record.id,
            detail={
                "document_id": document.id,
                "status": "succeeded",
                "leads": record.leads_count,
                "heart_rate_bpm": record.heart_rate_bpm,
                "engine": engine.name,
                "device": engine.device,
                "algorithm": record.algorithm_version,
            },
        )
        db.commit()
        logger.info(
            "ECG record %s succeeded (%d leads, device=%s).",
            record.id,
            record.leads_count,
            engine.device,
        )
    except MedAtlasModuleError as exc:
        db.rollback()
        _fail(db, ECGRepository(db).get(record_id), str(exc))
        logger.warning("ECG record %s failed: %s", record_id, exc)
    except Exception as exc:  # pragma: no cover - unexpected
        db.rollback()
        _fail(db, ECGRepository(db).get(record_id), f"Unexpected ECG failure: {exc}")
        logger.exception("ECG record %s crashed", record_id)
    finally:
        db.close()


def _json_default(value):  # type: ignore[no-untyped-def]
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _fail(db: Session, record: ECGRecordModel | None, message: str) -> None:
    if record is None:
        return
    record = ECGRepository(db).get(record.id)
    if record is None:
        return
    record.status = TaskStatus.FAILED.value
    record.error_message = message[:4000]
    record.finished_at = datetime.now(timezone.utc)
    audit_service.record(
        db,
        action=AuditAction.ECG_TASK_FINISHED,
        entity_type="ecg_record",
        entity_id=record.id,
        detail={"status": "failed", "error": message[:500]},
    )
    db.commit()


def export_ecg(
    db: Session,
    record: ECGRecordModel,
    *,
    fmt: str,
    user: User,
    ip_address: str | None = None,
) -> tuple[bytes, str, str]:
    if record.status != TaskStatus.SUCCEEDED.value or not record.report:
        raise HTTPException(status_code=409, detail="No successful ECG result to export.")
    report = record.report
    stem = f"ecg-{record.id[:8]}-page{record.page_number}"
    if fmt == "json":
        payload = {
            "record": report,
            "document_id": record.document_id,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "disclaimer": ECG_DISCLAIMER,
        }
        content = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        media_type = "application/json"
        filename = f"{stem}.json"
    elif fmt == "csv":
        content = _to_csv(report).encode("utf-8-sig")
        media_type = "text/csv"
        filename = f"{stem}.csv"
    elif fmt == "npz":
        content = _to_npz(report)
        media_type = "application/octet-stream"
        filename = f"{stem}.npz"
    else:
        raise HTTPException(status_code=400, detail="Supported formats: json, csv, npz.")
    audit_service.record(
        db,
        action=AuditAction.ECG_EXPORTED,
        actor=user,
        entity_type="ecg_record",
        entity_id=record.id,
        detail={"format": fmt},
        ip_address=ip_address,
    )
    db.commit()
    return content, media_type, filename


def _to_csv(report: dict) -> str:
    rows = ["lead,sample_index,time_s,amplitude_mv"]
    for lead in report.get("leads", []):
        sampling_rate = float(lead.get("sampling_rate") or 0)
        if sampling_rate <= 0:
            continue
        for index, value in enumerate(lead.get("samples", [])):
            rows.append(f"{lead['lead']},{index},{index / sampling_rate:.6f},{value:.6f}")
    return "\n".join(rows) + "\n"


def _to_npz(report: dict) -> bytes:
    buffer = io.BytesIO()
    arrays: dict[str, np.ndarray] = {}
    for lead in report.get("leads", []):
        name = str(lead["lead"])
        arrays[name] = np.asarray(lead.get("samples", []), dtype=np.float64)
        raw = lead.get("raw_samples")
        if raw:
            arrays[f"{name}_raw"] = np.asarray(raw, dtype=np.float64)
    metadata = {
        "sampling_rate": next(
            (lead.get("sampling_rate") for lead in report.get("leads", [])), None
        ),
        "amplitude_unit": "mV",
        "time_unit": "s",
        "paper_speed_mm_s": report.get("paper_speed"),
        "gain_mm_mv": report.get("gain"),
        "calibration": report.get("calibration"),
        "measurements": report.get("measurements"),
        "provenance": report.get("provenance"),
        "disclaimer": ECG_DISCLAIMER,
    }
    arrays["metadata"] = np.asarray(json.dumps(metadata, ensure_ascii=False))
    np.savez_compressed(buffer, **arrays)  # type: ignore[arg-type]
    return buffer.getvalue()
