from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import Role
from app.models.user import User
from app.repositories.documents import DocumentRepository
from app.repositories.ecg import ECGRepository
from app.schemas import (
    ECGProcessRequest,
    ECGRecordDetail,
    ECGRecordOut,
)
from app.security.deps import get_current_user, require_roles
from app.services import ecg_service

router = APIRouter(tags=["ecg"])

WRITE_ROLES = (Role.ADMIN, Role.RESEARCHER)


@router.post("/documents/{document_id}/ecg", response_model=ECGRecordOut, status_code=201)
def start_ecg_analysis(
    document_id: str,
    payload: ECGProcessRequest,
    request: Request,
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> ECGRecordOut:
    document = DocumentRepository(db).get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    options = payload.model_dump(exclude_none=True)
    record = ecg_service.create_ecg_record(
        db,
        document,
        page_number=payload.page_number,
        options=options,
        user=current_user,
        ip_address=request.client.host if request.client else None,
    )
    return ECGRecordOut.model_validate(record)


@router.get("/documents/{document_id}/ecg", response_model=list[ECGRecordOut])
def list_document_ecg(
    document_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ECGRecordOut]:
    if DocumentRepository(db).get(document_id) is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return [
        ECGRecordOut.model_validate(record)
        for record in ECGRepository(db).list_for_document(document_id)
    ]


@router.get("/ecg", response_model=list[ECGRecordOut])
def list_ecg_records(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: str | None = Query(default=None),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ECGRecordOut]:
    return [
        ECGRecordOut.model_validate(record)
        for record in ECGRepository(db).list(offset=offset, limit=limit, status=status)
    ]


@router.get("/ecg/{record_id}", response_model=ECGRecordDetail)
def get_ecg_record(
    record_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ECGRecordDetail:
    record = ECGRepository(db).get(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="ECG record not found.")
    return ECGRecordDetail.model_validate(record)


@router.get("/ecg/{record_id}/export")
def export_ecg_record(
    record_id: str,
    request: Request,
    format: str = Query(default="json", pattern="^(json|csv|npz)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    record = ECGRepository(db).get(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="ECG record not found.")
    content, media_type, filename = ecg_service.export_ecg(
        db,
        record,
        fmt=format,
        user=current_user,
        ip_address=request.client.host if request.client else None,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
        },
    )
