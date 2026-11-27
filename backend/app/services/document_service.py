from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.document import Document, DocumentPage
from app.models.enums import AuditAction, DocumentStatus
from app.models.user import User
from app.repositories.documents import DocumentRepository
from app.repositories.patients import PatientRepository
from app.repositories.reviews import ReviewRepository
from app.services import audit_service
from app.storage import get_storage
from modules.common import MedAtlasModuleError
from modules.document_parser import load_document
from modules.quality_control import verify_ocr_export


def _safe_filename(filename: str) -> str:
    # Keep only the basename; never use the client filename as a storage path.
    return filename.replace("\\", "/").split("/")[-1][:255]


_CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".bmp": "image/bmp",
}


def _validated_content_type(filename: str) -> str:
    """Derive media type from the validated extension, never from the client."""
    from pathlib import Path

    return _CONTENT_TYPES.get(Path(filename).suffix.lower(), "application/octet-stream")


def create_document(
    db: Session,
    *,
    filename: str,
    content_type: str,
    data: bytes,
    user: User,
    patient_id: str | None = None,
    encounter_id: str | None = None,
    ip_address: str | None = None,
) -> Document:
    import hashlib
    import uuid
    from pathlib import Path

    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the {settings.max_upload_mb} MB upload limit.",
        )
    filename = _safe_filename(filename)
    if not filename:
        raise HTTPException(status_code=422, detail="A filename is required.")

    if patient_id and not PatientRepository(db).get(patient_id):
        raise HTTPException(status_code=404, detail="Patient not found.")
    if encounter_id and not PatientRepository(db).get_encounter(encounter_id):
        raise HTTPException(status_code=404, detail="Encounter not found.")

    try:
        parsed = load_document(
            data,
            filename,
            render_dpi=settings.ocr_render_dpi,
            max_pixels=settings.ocr_max_image_pixels,
        )
    except MedAtlasModuleError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    doc_id = str(uuid.uuid4())
    suffix = Path(filename).suffix.lower()
    original_key = f"documents/{doc_id}/original{suffix}"
    media_type = _validated_content_type(filename)
    storage = get_storage()
    stored_keys: list[str] = []
    try:
        storage.put_bytes(original_key, data, media_type)
        stored_keys.append(original_key)
        page_rows: list[DocumentPage] = []
        for page in parsed.pages:
            page_key = f"documents/{doc_id}/pages/page-{page.page_number:04d}.png"
            storage.put_bytes(page_key, page.image_png, "image/png")
            stored_keys.append(page_key)
            page_rows.append(
                DocumentPage(
                    document_id=doc_id,
                    page_number=page.page_number,
                    width=page.width,
                    height=page.height,
                    image_storage_key=page_key,
                    has_text_layer=page.has_text_layer,
                    render_dpi=page.render_dpi,
                    text_layer=page.text_blocks,
                )
            )
    except Exception as exc:
        for key in stored_keys:
            try:
                storage.delete(key)
            except Exception:
                pass
        raise HTTPException(status_code=502, detail=f"File storage failed: {exc}") from exc

    document = Document(
        id=doc_id,
        patient_id=patient_id,
        encounter_id=encounter_id,
        original_filename=filename,
        content_type=media_type,
        storage_key=original_key,
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        page_count=parsed.page_count,
        document_type=parsed.document_type,
        status=DocumentStatus.UPLOADED.value,
        created_by=user.id,
    )
    repo = DocumentRepository(db)
    repo.add(document)
    for row in page_rows:
        repo.add_page(row)
    audit_service.record(
        db,
        action=AuditAction.DOCUMENT_UPLOADED,
        actor=user,
        entity_type="document",
        entity_id=document.id,
        detail={
            "filename": filename,
            "size_bytes": len(data),
            "page_count": parsed.page_count,
            "document_type": parsed.document_type,
            "warnings": parsed.warnings,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(document)
    return document


def build_document_detail(db: Session, document: Document) -> dict[str, Any]:
    pages = DocumentRepository(db).pages(document.id)
    latest_task = DocumentRepository(db).latest_task(document.id)
    review = ReviewRepository(db).get_by_document(document.id)
    detail = {
        "id": document.id,
        "patient_id": document.patient_id,
        "encounter_id": document.encounter_id,
        "original_filename": document.original_filename,
        "content_type": document.content_type,
        "size_bytes": document.size_bytes,
        "sha256": document.sha256,
        "page_count": document.page_count,
        "document_type": document.document_type,
        "status": document.status,
        "error_message": document.error_message,
        "created_by": document.created_by,
        "created_at": document.created_at,
        "updated_at": document.updated_at,
        "pages": [
            {
                "page_number": page.page_number,
                "width": page.width,
                "height": page.height,
                "has_text_layer": page.has_text_layer,
                "render_dpi": page.render_dpi,
            }
            for page in pages
        ],
        "latest_task": _task_summary(latest_task),
        "review_task": _review_summary(review),
    }
    return detail


def _task_summary(task) -> dict[str, Any] | None:  # type: ignore[no-untyped-def]
    if task is None:
        return None
    return {
        "id": task.id,
        "document_id": task.document_id,
        "status": task.status,
        "engine": task.engine,
        "progress": task.progress,
        "error_message": task.error_message,
        "created_at": task.created_at,
        "started_at": task.started_at,
        "finished_at": task.finished_at,
    }


def _review_summary(review) -> dict[str, Any] | None:  # type: ignore[no-untyped-def]
    if review is None:
        return None
    return {
        "id": review.id,
        "document_id": review.document_id,
        "ocr_task_id": review.ocr_task_id,
        "status": review.status,
        "priority": review.priority,
        "assigned_to": review.assigned_to,
        "decided_by": review.decided_by,
        "decided_at": review.decided_at,
        "created_at": review.created_at,
        "updated_at": review.updated_at,
    }


def get_page_image(db: Session, document_id: str, page_number: int) -> bytes:
    page = DocumentRepository(db).get_page(document_id, page_number)
    if page is None:
        raise HTTPException(status_code=404, detail="Page not found.")
    try:
        return get_storage().get_bytes(page.image_storage_key)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Stored page is unavailable: {exc}") from exc


def delete_document(db: Session, document: Document, user: User, *, ip: str | None = None) -> None:
    storage = get_storage()
    keys = [document.storage_key]
    keys.extend(page.image_storage_key for page in DocumentRepository(db).pages(document.id))
    audit_service.record(
        db,
        action=AuditAction.DOCUMENT_DELETED,
        actor=user,
        entity_type="document",
        entity_id=document.id,
        detail={"filename": document.original_filename},
        ip_address=ip,
    )
    db.delete(document)
    db.commit()
    for key in keys:
        try:
            storage.delete(key)
        except Exception:
            pass


def export_document(
    db: Session,
    document: Document,
    *,
    fmt: str,
    user: User,
    include_revisions: bool = True,
    ip: str | None = None,
) -> tuple[bytes, str, str]:
    latest_task = DocumentRepository(db).latest_succeeded_task(document.id)
    if latest_task is None or not latest_task.results:
        raise HTTPException(
            status_code=409, detail="No successful OCR results exist for this document."
        )
    review = ReviewRepository(db).get_by_document(document.id)
    revisions = ReviewRepository(db).revisions(review.id) if (include_revisions and review) else []

    revision_map: dict[tuple[int, str], str] = {}
    for revision in revisions:
        if revision.field_path == "text" and revision.revised_value is not None:
            revision_map[(revision.page_number, revision.block_id)] = revision.revised_value

    pages: list[dict[str, Any]] = []
    for result in latest_task.results:
        blocks = []
        for block in result.blocks:
            item = dict(block)
            key = (result.page_number, block.get("block_id", ""))
            if key in revision_map:
                item["reviewed_text"] = revision_map[key]
            blocks.append(item)
        pages.append(
            {
                "page_number": result.page_number,
                "width": next(
                    (
                        p.width
                        for p in DocumentRepository(db).pages(document.id)
                        if p.page_number == result.page_number
                    ),
                    0,
                ),
                "height": next(
                    (
                        p.height
                        for p in DocumentRepository(db).pages(document.id)
                        if p.page_number == result.page_number
                    ),
                    0,
                ),
                "text_source": result.text_source,
                "engine": result.engine,
                "engine_version": result.engine_version,
                "processing_ms": result.processing_ms,
                "warnings": result.warnings,
                "candidate_fields": result.result_metadata.get("candidate_fields", []),
                "tables": result.result_metadata.get("tables", []),
                "blocks": blocks,
            }
        )

    payload = {
        "document": {
            "id": document.id,
            "original_filename": document.original_filename,
            "sha256": document.sha256,
            "page_count": document.page_count,
            "document_type": document.document_type,
            "created_at": document.created_at.isoformat(),
        },
        "task_id": latest_task.id,
        "engine": latest_task.engine,
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "disclaimer": (
            "OCR output is an auxiliary research result and requires human review; "
            "it is not a clinical diagnosis."
        ),
        "review": {
            "review_task_id": review.id if review else None,
            "status": review.status if review else "not_created",
            "revisions": [
                {
                    "page_number": r.page_number,
                    "block_id": r.block_id,
                    "original_value": r.original_value,
                    "revised_value": r.revised_value,
                    "reason": r.reason,
                    "revised_at": r.created_at.isoformat(),
                }
                for r in revisions
            ],
        },
        "pages": pages,
    }
    report = verify_ocr_export(payload)
    if not report.ok:
        raise HTTPException(
            status_code=500,
            detail={
                "message": "Export integrity check failed.",
                "issues": [issue.message for issue in report.issues],
            },
        )

    audit_service.record(
        db,
        action=AuditAction.EXPORTED,
        actor=user,
        entity_type="document",
        entity_id=document.id,
        detail={"format": fmt, "task_id": latest_task.id},
        ip_address=ip,
    )
    db.commit()

    stem = "".join(
        ch if ch.isalnum() or ch in "-_" else "_"
        for ch in document.original_filename.rsplit(".", 1)[0]
    )
    if fmt == "json":
        content = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        return content, "application/json", f"{stem}-ocr.json"
    if fmt == "csv":
        return _to_csv(payload).encode("utf-8-sig"), "text/csv", f"{stem}-ocr.csv"
    raise HTTPException(status_code=400, detail="Supported export formats: json, csv.")


def _to_csv(payload: dict[str, Any]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "document_id",
            "page_number",
            "block_id",
            "type",
            "text",
            "reviewed_text",
            "confidence",
            "x0",
            "y0",
            "x1",
            "y1",
            "extraction_method",
            "engine",
        ]
    )
    document_id = payload["document"]["id"]
    for page in payload["pages"]:
        for block in page["blocks"]:
            bbox = block.get("bbox") or [None, None, None, None]
            writer.writerow(
                [
                    document_id,
                    page["page_number"],
                    block.get("block_id"),
                    block.get("type"),
                    block.get("text"),
                    block.get("reviewed_text", ""),
                    block.get("confidence"),
                    bbox[0],
                    bbox[1],
                    bbox[2],
                    bbox[3],
                    block.get("source", {}).get("extraction_method"),
                    page.get("engine"),
                ]
            )
    return buffer.getvalue()
