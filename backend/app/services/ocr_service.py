from __future__ import annotations

import traceback
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import get_logger
from app.db.session import SessionLocal
from app.models.document import Document
from app.models.enums import AuditAction, DocumentStatus, ReviewStatus, TaskStatus
from app.models.review import ReviewTask
from app.models.task import OCRResult, OCRTask
from app.repositories.documents import DocumentRepository
from app.repositories.reviews import ReviewRepository
from app.repositories.tasks import TaskRepository
from app.services import audit_service
from app.services.dispatch import get_dispatcher
from app.storage import get_storage
from modules.common import MedAtlasModuleError
from modules.ocr import OCRPageInput, create_engine, process_page
from modules.ocr.engines import OCREngine

logger = get_logger(__name__)


def create_ocr_task(
    db: Session,
    document: Document,
    *,
    user,
    options: dict | None = None,
    ip_address: str | None = None,
) -> OCRTask:
    repo = TaskRepository(db)
    active = repo.active_for_document(document.id)
    if active is not None:
        raise HTTPException(
            status_code=409,
            detail=f"An OCR task ({active.id}) is already queued or running for this document.",
        )
    engine_name = settings.ocr_engine
    task = OCRTask(
        document_id=document.id,
        status=TaskStatus.QUEUED.value,
        engine=engine_name,
        options=options or {},
        created_by=user.id,
    )
    repo.add(task)
    document.status = DocumentStatus.PROCESSING.value
    document.error_message = None
    audit_service.record(
        db,
        action=AuditAction.OCR_TASK_CREATED,
        actor=user,
        entity_type="ocr_task",
        entity_id=task.id,
        detail={"document_id": document.id, "engine": engine_name, "options": task.options},
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(task)

    try:
        celery_id = get_dispatcher().dispatch_ocr(task.id)
        if celery_id:
            task.celery_task_id = celery_id
            db.commit()
    except Exception as exc:
        task.status = TaskStatus.FAILED.value
        task.error_message = f"Task dispatch failed: {exc}"
        task.finished_at = datetime.now(timezone.utc)
        document.status = DocumentStatus.FAILED.value
        document.error_message = task.error_message
        db.commit()
        logger.error("Task dispatch failed for %s: %s", task.id, exc)
        raise HTTPException(status_code=503, detail=task.error_message) from exc
    return task


def execute_ocr_task(task_id: str) -> None:
    """Worker entry point. Runs in a Celery worker or local thread."""
    db = SessionLocal()
    task: OCRTask | None = None
    try:
        task = db.get(OCRTask, task_id)
        if task is None:
            logger.warning("OCR task %s no longer exists; skipping.", task_id)
            return
        if task.status == TaskStatus.CANCELLED.value:
            return

        document = db.get(Document, task.document_id)
        if document is None:
            _fail(db, task, "Source document no longer exists.")
            return

        task.status = TaskStatus.RUNNING.value
        task.started_at = datetime.now(timezone.utc)
        task.progress = 0
        task.error_message = None
        document.status = DocumentStatus.PROCESSING.value
        db.commit()

        pages = DocumentRepository(db).pages(document.id)
        if not pages:
            _fail(db, task, "Document has no rendered pages.")
            return

        options = task.options or {}
        engine_name = str(options.get("engine") or settings.ocr_engine)
        min_text_chars = int(options.get("min_text_chars") or settings.ocr_min_text_chars)
        include_tables = bool(options.get("include_tables", True))
        engine: OCREngine | None = None

        storage = get_storage()
        total = len(pages)
        for index, page in enumerate(pages):
            text_layer_chars = sum(
                len(str(block.get("text", "")).strip()) for block in (page.text_layer or [])
            )
            needs_ocr = not (page.has_text_layer and text_layer_chars >= min_text_chars)
            if needs_ocr and engine is None:
                engine = create_engine(engine_name, settings.ocr_device)
            image_bytes = storage.get_bytes(page.image_storage_key)
            page_input = OCRPageInput(
                page_number=page.page_number,
                width=page.width,
                height=page.height,
                image_bytes=image_bytes,
                has_text_layer=page.has_text_layer,
                text_blocks=page.text_layer or [],
            )
            output = process_page(
                page_input,
                engine,
                min_text_chars=min_text_chars,
                include_tables=include_tables,
            )
            result = OCRResult(
                task_id=task.id,
                document_id=document.id,
                page_number=output.page_number,
                blocks=output.blocks,
                raw_text=output.raw_text,
                engine=output.engine,
                engine_version=output.engine_version,
                text_source=output.text_source,
                processing_ms=output.processing_ms,
                warnings=output.warnings,
                result_metadata={
                    **output.result_metadata,
                    "page": {
                        "width": output.width,
                        "height": output.height,
                        "render_dpi": page.render_dpi,
                    },
                },
            )
            db.add(result)
            task.progress = int((index + 1) / total * 90)
            db.commit()

        task.progress = 95
        db.commit()

        document.status = DocumentStatus.COMPLETED.value
        document.error_message = None
        task.status = TaskStatus.SUCCEEDED.value
        task.progress = 100
        task.finished_at = datetime.now(timezone.utc)

        review_repo = ReviewRepository(db)
        existing = review_repo.get_by_document(document.id)
        if existing is None or existing.ocr_task_id != task.id:
            if existing is not None and existing.status in {
                ReviewStatus.PENDING.value,
                ReviewStatus.IN_REVIEW.value,
            }:
                existing.status = ReviewStatus.REJECTED.value
                existing.decided_at = datetime.now(timezone.utc)
                existing.note = f"Superseded by re-run OCR task {task.id}."
            review_repo.add(
                ReviewTask(
                    document_id=document.id,
                    ocr_task_id=task.id,
                    status=ReviewStatus.PENDING.value,
                )
            )
        audit_service.record(
            db,
            action=AuditAction.OCR_TASK_FINISHED,
            entity_type="ocr_task",
            entity_id=task.id,
            detail={
                "document_id": document.id,
                "status": "succeeded",
                "pages": total,
                "engine": engine.name if engine else "pdfium",
                "engine_version": engine.version if engine else None,
                "device": engine.device if engine else "none",
            },
        )
        db.commit()
        logger.info(
            "OCR task %s succeeded (%d pages, engine=%s).",
            task.id,
            total,
            engine.name if engine else "pdfium",
        )
    except MedAtlasModuleError as exc:
        db.rollback()
        _fail(db, task, str(exc))
        logger.warning("OCR task %s failed: %s", task_id, exc)
    except Exception as exc:  # pragma: no cover - unexpected
        db.rollback()
        _fail(db, task, f"Unexpected OCR failure: {exc}")
        logger.error("OCR task %s crashed: %s\n%s", task_id, exc, traceback.format_exc())
    finally:
        db.close()


def _fail(db: Session, task: OCRTask | None, message: str) -> None:
    if task is None:
        return
    task = db.get(OCRTask, task.id)
    if task is None:
        return
    task.status = TaskStatus.FAILED.value
    task.error_message = message[:4000]
    task.finished_at = datetime.now(timezone.utc)
    document = db.get(Document, task.document_id)
    if document is not None:
        document.status = DocumentStatus.FAILED.value
        document.error_message = message[:4000]
    audit_service.record(
        db,
        action=AuditAction.OCR_TASK_FINISHED,
        entity_type="ocr_task",
        entity_id=task.id,
        detail={"document_id": task.document_id, "status": "failed", "error": message[:500]},
    )
    db.commit()


def recover_interrupted_tasks() -> int:
    """Mark tasks left running by a crashed process as failed (never as success)."""
    db = SessionLocal()
    try:
        tasks = TaskRepository(db).list_all(limit=1000)
        count = 0
        for task in tasks:
            if task.status == TaskStatus.RUNNING.value:
                task.status = TaskStatus.FAILED.value
                task.error_message = (
                    "Worker was interrupted before completion. Re-submit the OCR task."
                )
                task.finished_at = datetime.now(timezone.utc)
                document = db.get(Document, task.document_id)
                if document is not None and document.status == DocumentStatus.PROCESSING.value:
                    document.status = DocumentStatus.FAILED.value
                    document.error_message = task.error_message
                count += 1
        if count:
            db.commit()
        return count
    finally:
        db.close()
