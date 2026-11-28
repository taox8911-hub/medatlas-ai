from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.document import Document
from app.models.enums import AuditAction, TaskStatus
from app.models.temperature import TemperatureCorrectionModel, TemperatureRecordModel
from app.models.user import User, new_uuid
from app.repositories.documents import DocumentRepository
from app.repositories.temperature import TemperatureRepository
from app.services import audit_service
from app.services.dispatch import get_dispatcher
from app.storage import get_storage
from modules.common import MedAtlasModuleError
from modules.medical_chart.temperature import analyze_temperature_chart
from modules.medical_chart.temperature.pipeline import TemperatureAnalysisOptions
from modules.ocr.engines import create_engine

logger = get_logger(__name__)

TEMPERATURE_DISCLAIMER = (
    "Vital-sign chart digitisation is an auxiliary research result. Values are "
    "estimates from the image and must be reviewed by a qualified clinician; this "
    "is not a diagnosis or a medical device output."
)

SERIES_RANGES = {
    "temperature": (30.0, 45.0),
    "pulse": (20.0, 250.0),
    "respiration": (0.0, 100.0),
    "pain": (0.0, 10.0),
}


def create_temperature_record(
    db: Session,
    document: Document,
    *,
    page_number: int,
    options: dict,
    user: User,
    ip_address: str | None = None,
) -> TemperatureRecordModel:
    repo = TemperatureRepository(db)
    if repo.active_for_document(document.id) is not None:
        raise HTTPException(
            status_code=409,
            detail="A temperature-chart analysis is already queued or running for this document.",
        )
    if DocumentRepository(db).get_page(document.id, page_number) is None:
        raise HTTPException(status_code=404, detail="Requested document page not found.")
    record = TemperatureRecordModel(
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
        action=AuditAction.TEMPERATURE_TASK_CREATED,
        actor=user,
        entity_type="temperature_record",
        entity_id=record.id,
        detail={"document_id": document.id, "page_number": page_number, "options": options},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(record)
    try:
        get_dispatcher().dispatch_chart(record.id)
    except Exception as exc:
        record.status = TaskStatus.FAILED.value
        record.error_message = f"Temperature task dispatch failed: {exc}"
        record.finished_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(status_code=503, detail=record.error_message) from exc
    return record


def execute_temperature_record(record_id: str) -> None:
    db = SessionLocal()
    try:
        record = TemperatureRepository(db).get(record_id)
        if record is None:
            logger.warning("Temperature record %s no longer exists.", record_id)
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
        analysis_options = TemperatureAnalysisOptions(
            temperature_min_c=float(options.get("temperature_min_c", 35.0)),
            temperature_max_c=float(options.get("temperature_max_c", 42.0)),
            pulse_min_bpm=float(options.get("pulse_min_bpm", 40.0)),
            pulse_max_bpm=float(options.get("pulse_max_bpm", 140.0)),
            respiration_min=float(options.get("respiration_min", 10.0)),
            respiration_max=float(options.get("respiration_max", 40.0)),
            pain_min=float(options.get("pain_min", 0.0)),
            pain_max=float(options.get("pain_max", 10.0)),
            measurement_type_override=options.get("measurement_type_override"),
        )
        engine = create_engine(settings.ocr_engine, settings.ocr_device)
        chart = analyze_temperature_chart(
            image_bytes,
            source_document_id=document.id,
            page_number=record.page_number,
            options=analysis_options,
            ocr_engine=engine,
        )
        report = json.loads(json.dumps(chart.to_dict(), ensure_ascii=False, default=_json_default))
        record.report = report
        record.measurement_type = chart.measurement_type
        record.series_count = len(chart.series)
        record.algorithm_version = str(
            chart.provenance.algorithm or "temperature_chart_pipeline_v1"
        )
        record.status = TaskStatus.SUCCEEDED.value
        record.finished_at = datetime.now(timezone.utc)
        audit_service.record(
            db,
            action=AuditAction.TEMPERATURE_TASK_FINISHED,
            entity_type="temperature_record",
            entity_id=record.id,
            detail={
                "document_id": document.id,
                "status": "succeeded",
                "measurement_type": record.measurement_type,
                "series": sorted(chart.series),
                "series_count": record.series_count,
                "engine": engine.name,
                "device": engine.device,
                "algorithm": record.algorithm_version,
            },
        )
        db.commit()
        logger.info(
            "Temperature chart %s succeeded (%d series, measurement_type=%s).",
            record.id,
            record.series_count,
            record.measurement_type,
        )
    except MedAtlasModuleError as exc:
        db.rollback()
        _fail(db, TemperatureRepository(db).get(record_id), str(exc))
        logger.warning("Temperature chart %s failed: %s", record_id, exc)
    except Exception as exc:  # pragma: no cover - unexpected
        db.rollback()
        _fail(
            db,
            TemperatureRepository(db).get(record_id),
            f"Unexpected temperature-chart failure: {exc}",
        )
        logger.exception("Temperature chart %s crashed", record_id)
    finally:
        db.close()


def _json_default(value: Any) -> Any:
    import numpy as np

    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def _fail(db: Session, record: TemperatureRecordModel | None, message: str) -> None:
    if record is None:
        return
    record = TemperatureRepository(db).get(record.id)
    if record is None:
        return
    record.status = TaskStatus.FAILED.value
    record.error_message = message[:4000]
    record.finished_at = datetime.now(timezone.utc)
    audit_service.record(
        db,
        action=AuditAction.TEMPERATURE_TASK_FINISHED,
        entity_type="temperature_record",
        entity_id=record.id,
        detail={"status": "failed", "error": message[:500]},
    )
    db.commit()


def add_correction(
    db: Session,
    record: TemperatureRecordModel,
    *,
    series: str,
    point_index: int,
    revised_value: float,
    reason: str | None,
    user: User,
    ip_address: str | None = None,
) -> TemperatureCorrectionModel:
    if record.status != TaskStatus.SUCCEEDED.value or not record.report:
        raise HTTPException(status_code=409, detail="No successful chart result to correct.")
    points = record.report.get("series", {}).get(series)
    if not points:
        raise HTTPException(status_code=404, detail=f"Series '{series}' has no extracted points.")
    if point_index >= len(points):
        raise HTTPException(status_code=404, detail="Point index is out of range.")
    minimum, maximum = SERIES_RANGES.get(series, (-1e9, 1e9))
    if not minimum <= revised_value <= maximum:
        raise HTTPException(
            status_code=422,
            detail=f"Revised value for {series} must be between {minimum} and {maximum}.",
        )
    point = points[point_index]
    correction = TemperatureCorrectionModel(
        record_id=record.id,
        series=series,
        point_index=point_index,
        timestamp=point.get("timestamp"),
        original_value=float(point.get("value", 0)),
        revised_value=float(revised_value),
        reason=reason,
        corrected_by=user.id,
    )
    TemperatureRepository(db).add_correction(correction)
    audit_service.record(
        db,
        action=AuditAction.TEMPERATURE_CORRECTED,
        actor=user,
        entity_type="temperature_record",
        entity_id=record.id,
        detail={
            "series": series,
            "point_index": point_index,
            "timestamp": correction.timestamp,
            "original_value": correction.original_value,
            "revised_value": correction.revised_value,
            "reason": reason,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(correction)
    return correction


def _correction_map(
    corrections: list[TemperatureCorrectionModel],
) -> dict[tuple[str, int], TemperatureCorrectionModel]:
    latest: dict[tuple[str, int], TemperatureCorrectionModel] = {}
    for correction in corrections:
        latest[(correction.series, correction.point_index)] = correction
    return latest


def _effective_points(
    report: dict[str, Any], corrections: list[TemperatureCorrectionModel]
) -> dict[str, list[dict[str, Any]]]:
    latest = _correction_map(corrections)
    effective: dict[str, list[dict[str, Any]]] = {}
    for series, points in report.get("series", {}).items():
        effective[series] = []
        for index, point in enumerate(points):
            item = dict(point)
            correction = latest.get((series, index))
            if correction is not None:
                item["original_value"] = correction.original_value
                item["value"] = correction.revised_value
                item["reviewed_value"] = correction.revised_value
            effective[series].append(item)
    return effective


def merge_temperature_records(
    db: Session,
    *,
    record_ids: list[str],
    user: User,
    ip_address: str | None = None,
) -> TemperatureRecordModel:
    repo = TemperatureRepository(db)
    records: list[TemperatureRecordModel] = []
    for record_id in record_ids:
        record = repo.get(record_id)
        if record is None:
            raise HTTPException(
                status_code=404, detail=f"Temperature record {record_id} not found."
            )
        if record.status != TaskStatus.SUCCEEDED.value or not record.report:
            raise HTTPException(
                status_code=409,
                detail=f"Temperature record {record_id} has no successful report.",
            )
        records.append(record)
    if len({record.document_id for record in records}) > 1:
        # Cross-document merge is intentionally allowed only via the same patient in
        # a later phase; for now require one source document and distinct pages.
        raise HTTPException(
            status_code=422,
            detail="Merge currently requires records from the same document (different pages).",
        )
    warnings: list[str] = ["Merged report; source records remain unchanged."]
    merged_series: dict[str, dict[str, dict[str, Any]]] = {}
    all_timestamps: set[str] = set()
    for record in records:
        for series, points in (record.report or {}).get("series", {}).items():
            bucket = merged_series.setdefault(series, {})
            for point in points:
                timestamp = point.get("timestamp")
                if not timestamp:
                    warnings.append(
                        f"Dropped a {series} point without timestamp from record {record.id}."
                    )
                    continue
                all_timestamps.add(timestamp)
                existing = bucket.get(timestamp)
                if existing is None:
                    bucket[timestamp] = dict(point)
                else:
                    warnings.append(
                        f"Duplicate {series} point at {timestamp}; kept the first value."
                    )
    ordered_timestamps = sorted(all_timestamps)
    index_by_timestamp = {timestamp: index for index, timestamp in enumerate(ordered_timestamps)}
    merged_series_payload: dict[str, list[dict[str, Any]]] = {}
    for series, bucket in merged_series.items():
        merged_points: list[dict[str, Any]] = []
        for timestamp in sorted(bucket):
            point = dict(bucket[timestamp])
            point["column_index"] = index_by_timestamp[timestamp]
            merged_points.append(point)
        merged_series_payload[series] = merged_points

    measurement_types = {record.measurement_type for record in records}
    measurement_type = next(iter(measurement_types)) if len(measurement_types) == 1 else "unknown"
    if measurement_type == "unknown":
        warnings.append("Merged records have mixed or unknown temperature measurement types.")
    blood_pressure = [
        point
        for record in records
        for point in ((record.report or {}).get("blood_pressure") or [])
        if point.get("timestamp")
    ]
    blood_pressure.sort(key=lambda item: item["timestamp"])
    merged_id = new_uuid()
    first = records[0]
    report = {
        "id": merged_id,
        "source_document_id": first.document_id,
        "page_number": 0,
        "measurement_type": measurement_type,
        "series": merged_series_payload,
        "legend": (first.report or {}).get("legend", []),
        "axis": (first.report or {}).get("axis", {}),
        "timestamps": ordered_timestamps,
        "blood_pressure": blood_pressure,
        "image_quality": {
            "score": round(
                sum(
                    float((r.report or {}).get("image_quality", {}).get("score", 0))
                    for r in records
                )
                / len(records),
                3,
            ),
            "merged_records": len(records),
        },
        "warnings": warnings,
        "provenance": {
            "algorithm": "temperature_chart_merge_v1",
            "merged_from": [record.id for record in records],
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
    }
    merged = TemperatureRecordModel(
        id=merged_id,
        document_id=first.document_id,
        page_number=0,
        status=TaskStatus.SUCCEEDED.value,
        options={"merged_from": [record.id for record in records]},
        report=report,
        measurement_type=measurement_type,
        series_count=len(merged_series_payload),
        engine="merge",
        algorithm_version="temperature_chart_merge_v1",
        created_by=user.id,
        started_at=datetime.now(timezone.utc),
        finished_at=datetime.now(timezone.utc),
    )
    repo.add(merged)
    audit_service.record(
        db,
        action=AuditAction.TEMPERATURE_MERGED,
        actor=user,
        entity_type="temperature_record",
        entity_id=merged.id,
        detail={"merged_from": [record.id for record in records]},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(merged)
    return merged


def export_temperature(
    db: Session,
    record: TemperatureRecordModel,
    *,
    fmt: str,
    user: User,
    ip_address: str | None = None,
) -> tuple[bytes, str, str]:
    if record.status != TaskStatus.SUCCEEDED.value or not record.report:
        raise HTTPException(status_code=409, detail="No successful chart result to export.")
    corrections = TemperatureRepository(db).corrections(record.id)
    effective = _effective_points(record.report, corrections)
    stem = f"temperature-{record.id[:8]}-page{record.page_number}"
    if fmt == "json":
        payload = {
            "record": {**record.report, "series": effective},
            "corrections": [
                {
                    "series": correction.series,
                    "point_index": correction.point_index,
                    "timestamp": correction.timestamp,
                    "original_value": correction.original_value,
                    "revised_value": correction.revised_value,
                    "reason": correction.reason,
                    "created_at": correction.created_at.isoformat(),
                }
                for correction in corrections
            ],
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "disclaimer": TEMPERATURE_DISCLAIMER,
        }
        content = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        media_type = "application/json"
        filename = f"{stem}.json"
    elif fmt == "csv":
        content = _to_csv(record.report, effective).encode("utf-8-sig")
        media_type = "text/csv"
        filename = f"{stem}.csv"
    else:
        raise HTTPException(status_code=400, detail="Supported formats: json, csv.")
    audit_service.record(
        db,
        action=AuditAction.TEMPERATURE_EXPORTED,
        actor=user,
        entity_type="temperature_record",
        entity_id=record.id,
        detail={"format": fmt},
        ip_address=ip_address,
    )
    db.commit()
    return content, media_type, filename


def _to_csv(report: dict[str, Any], effective: dict[str, list[dict[str, Any]]]) -> str:
    rows = ["timestamp,series,value,unit,original_value,reviewed_value,secondary_value"]
    for series, points in effective.items():
        for point in points:
            original = point.get("original_value", point.get("value", ""))
            reviewed = point.get("reviewed_value", "")
            rows.append(
                ",".join(
                    [
                        str(point.get("timestamp") or ""),
                        series,
                        str(point.get("value", "")),
                        str(point.get("unit", "")),
                        str(original),
                        str(reviewed),
                        "",
                    ]
                )
            )
    for point in report.get("blood_pressure") or []:
        rows.append(
            ",".join(
                [
                    str(point.get("timestamp") or ""),
                    "blood_pressure",
                    str(point.get("systolic", "")),
                    "mmHg",
                    str(point.get("systolic", "")),
                    "",
                    str(point.get("diastolic", "")),
                ]
            )
        )
    return "\n".join(rows) + "\n"
