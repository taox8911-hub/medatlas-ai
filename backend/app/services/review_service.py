from __future__ import annotations

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.document import Document
from app.models.enums import AuditAction, ReviewStatus
from app.models.review import FieldRevision, ReviewTask
from app.models.user import User
from app.repositories.reviews import ReviewRepository
from app.repositories.tasks import TaskRepository
from app.services import audit_service


def _review_or_404(db: Session, review_id: str) -> ReviewTask:
    review = ReviewRepository(db).get(review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review task not found.")
    return review


def add_revision(
    db: Session,
    review_id: str,
    *,
    result_id: str,
    page_number: int,
    block_id: str,
    field_path: str,
    original_value: str | None,
    revised_value: str | None,
    reason: str | None,
    user: User,
) -> FieldRevision:
    review = _review_or_404(db, review_id)
    if review.status in {ReviewStatus.APPROVED.value, ReviewStatus.REJECTED.value}:
        raise HTTPException(status_code=409, detail="Review is already decided.")
    result = TaskRepository(db).result(result_id)
    if result is None or result.task_id != review.ocr_task_id:
        raise HTTPException(status_code=404, detail="OCR result does not belong to this review.")
    if result.page_number != page_number:
        raise HTTPException(status_code=422, detail="Page number does not match the OCR result.")
    block = next((b for b in result.blocks if b.get("block_id") == block_id), None)
    if block is None:
        raise HTTPException(status_code=404, detail="OCR block not found on this result.")
    original = original_value if original_value is not None else block.get("text")
    if revised_value is None:
        raise HTTPException(status_code=422, detail="revised_value is required.")
    revision = FieldRevision(
        review_task_id=review.id,
        result_id=result.id,
        page_number=page_number,
        block_id=block_id,
        field_path=field_path,
        original_value=original,
        revised_value=revised_value,
        reason=reason,
        revised_by=user.id,
        algorithm_version=str(result.result_metadata.get("algorithm_version", "")),
    )
    ReviewRepository(db).add_revision(revision)
    if review.status == ReviewStatus.PENDING.value:
        review.status = ReviewStatus.IN_REVIEW.value
    audit_service.record(
        db,
        action=AuditAction.FIELD_REVISED,
        actor=user,
        entity_type="review_task",
        entity_id=review.id,
        detail={
            "result_id": result_id,
            "block_id": block_id,
            "original_value": original,
            "revised_value": revised_value,
        },
    )
    db.commit()
    db.refresh(revision)
    return revision


def decide(
    db: Session,
    review_id: str,
    *,
    decision: str,
    note: str | None,
    user: User,
) -> ReviewTask:
    if decision not in {"approve", "reject"}:
        raise HTTPException(status_code=422, detail="decision must be 'approve' or 'reject'.")
    review = _review_or_404(db, review_id)
    if review.status in {ReviewStatus.APPROVED.value, ReviewStatus.REJECTED.value}:
        raise HTTPException(status_code=409, detail="Review has already been decided.")
    review.status = (
        ReviewStatus.APPROVED.value if decision == "approve" else ReviewStatus.REJECTED.value
    )
    review.decided_by = user.id
    review.decided_at = datetime.now(timezone.utc)
    if note:
        review.note = note
    audit_service.record(
        db,
        action=(
            AuditAction.REVIEW_APPROVED if decision == "approve" else AuditAction.REVIEW_REJECTED
        ),
        actor=user,
        entity_type="review_task",
        entity_id=review.id,
        detail={"note": note, "document_id": review.document_id},
    )
    db.commit()
    db.refresh(review)
    return review


def review_payload(db: Session, review: ReviewTask) -> dict:
    document = db.get(Document, review.document_id)
    revisions = ReviewRepository(db).revisions(review.id)
    payload = {
        "id": review.id,
        "document_id": review.document_id,
        "ocr_task_id": review.ocr_task_id,
        "status": review.status,
        "priority": review.priority,
        "assigned_to": review.assigned_to,
        "decided_by": review.decided_by,
        "decided_at": review.decided_at,
        "note": review.note,
        "created_at": review.created_at,
        "updated_at": review.updated_at,
        "document": (
            {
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
            }
            if document
            else None
        ),
        "revisions": [
            {
                "id": r.id,
                "review_task_id": r.review_task_id,
                "result_id": r.result_id,
                "page_number": r.page_number,
                "block_id": r.block_id,
                "field_path": r.field_path,
                "original_value": r.original_value,
                "revised_value": r.revised_value,
                "reason": r.reason,
                "revised_by": r.revised_by,
                "created_at": r.created_at,
            }
            for r in revisions
        ],
    }
    return payload
