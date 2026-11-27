from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import Role
from app.models.user import User
from app.repositories.reviews import ReviewRepository
from app.schemas import ReviewDecision, ReviewOut, RevisionCreate, RevisionOut
from app.security.deps import get_current_user, require_roles
from app.services import review_service

router = APIRouter(prefix="/reviews", tags=["reviews"])

REVIEW_ROLES = (Role.ADMIN, Role.REVIEWER)


@router.get("", response_model=list[ReviewOut])
def list_reviews(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: str | None = Query(default=None),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReviewOut]:
    reviews = ReviewRepository(db).list_all(offset=offset, limit=limit, status=status)
    return [ReviewOut.model_validate(review_service.review_payload(db, r)) for r in reviews]


@router.get("/{review_id}", response_model=ReviewOut)
def get_review(
    review_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReviewOut:
    review = ReviewRepository(db).get(review_id)
    if review is None:
        raise HTTPException(status_code=404, detail="Review task not found.")
    return ReviewOut.model_validate(review_service.review_payload(db, review))


@router.post("/{review_id}/revisions", response_model=RevisionOut, status_code=201)
def add_revision(
    review_id: str,
    payload: RevisionCreate,
    current_user: User = Depends(require_roles(*REVIEW_ROLES)),
    db: Session = Depends(get_db),
) -> RevisionOut:
    revision = review_service.add_revision(
        db,
        review_id,
        result_id=payload.result_id,
        page_number=payload.page_number,
        block_id=payload.block_id,
        field_path=payload.field_path,
        original_value=payload.original_value,
        revised_value=payload.revised_value,
        reason=payload.reason,
        user=current_user,
    )
    return RevisionOut.model_validate(revision)


@router.post("/{review_id}/approve", response_model=ReviewOut)
def approve_review(
    review_id: str,
    payload: ReviewDecision,
    request: Request,
    current_user: User = Depends(require_roles(*REVIEW_ROLES)),
    db: Session = Depends(get_db),
) -> ReviewOut:
    review = review_service.decide(
        db, review_id, decision="approve", note=payload.note, user=current_user
    )
    return ReviewOut.model_validate(review_service.review_payload(db, review))


@router.post("/{review_id}/reject", response_model=ReviewOut)
def reject_review(
    review_id: str,
    payload: ReviewDecision,
    current_user: User = Depends(require_roles(*REVIEW_ROLES)),
    db: Session = Depends(get_db),
) -> ReviewOut:
    review = review_service.decide(
        db, review_id, decision="reject", note=payload.note, user=current_user
    )
    return ReviewOut.model_validate(review_service.review_payload(db, review))
