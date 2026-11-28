from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import Role
from app.models.user import User
from app.repositories.documents import DocumentRepository
from app.repositories.temperature import TemperatureRepository
from app.schemas import (
    TemperatureCorrectionCreate,
    TemperatureCorrectionOut,
    TemperatureMergeRequest,
    TemperatureProcessRequest,
    TemperatureRecordDetail,
    TemperatureRecordOut,
)
from app.security.deps import get_current_user, require_roles
from app.services import temperature_service

router = APIRouter(tags=["temperature"])

WRITE_ROLES = (Role.ADMIN, Role.RESEARCHER)
REVIEW_ROLES = (Role.ADMIN, Role.REVIEWER)


def _detail(db: Session, record) -> TemperatureRecordDetail:  # type: ignore[no-untyped-def]
    base = TemperatureRecordOut.model_validate(record).model_dump()
    corrections = TemperatureRepository(db).corrections(record.id)
    return TemperatureRecordDetail(
        **base,
        report=record.report,
        corrections=[TemperatureCorrectionOut.model_validate(item) for item in corrections],
    )


@router.post(
    "/documents/{document_id}/temperature",
    response_model=TemperatureRecordOut,
    status_code=201,
)
def start_temperature_analysis(
    document_id: str,
    payload: TemperatureProcessRequest,
    request: Request,
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> TemperatureRecordOut:
    document = DocumentRepository(db).get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    record = temperature_service.create_temperature_record(
        db,
        document,
        page_number=payload.page_number,
        options=payload.model_dump(),
        user=current_user,
        ip_address=request.client.host if request.client else None,
    )
    return TemperatureRecordOut.model_validate(record)


@router.get(
    "/documents/{document_id}/temperature",
    response_model=list[TemperatureRecordOut],
)
def list_document_temperature(
    document_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TemperatureRecordOut]:
    if DocumentRepository(db).get(document_id) is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return [
        TemperatureRecordOut.model_validate(record)
        for record in TemperatureRepository(db).list_for_document(document_id)
    ]


@router.get("/temperature", response_model=list[TemperatureRecordOut])
def list_temperature(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: str | None = Query(default=None),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TemperatureRecordOut]:
    return [
        TemperatureRecordOut.model_validate(record)
        for record in TemperatureRepository(db).list_all(offset=offset, limit=limit, status=status)
    ]


@router.get("/temperature/{record_id}", response_model=TemperatureRecordDetail)
def get_temperature_record(
    record_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TemperatureRecordDetail:
    record = TemperatureRepository(db).get(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Temperature record not found.")
    return _detail(db, record)


@router.post(
    "/temperature/{record_id}/corrections",
    response_model=TemperatureCorrectionOut,
    status_code=201,
)
def add_temperature_correction(
    record_id: str,
    payload: TemperatureCorrectionCreate,
    request: Request,
    current_user: User = Depends(require_roles(*REVIEW_ROLES)),
    db: Session = Depends(get_db),
) -> TemperatureCorrectionOut:
    record = TemperatureRepository(db).get(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Temperature record not found.")
    correction = temperature_service.add_correction(
        db,
        record,
        series=payload.series,
        point_index=payload.point_index,
        revised_value=payload.revised_value,
        reason=payload.reason,
        user=current_user,
        ip_address=request.client.host if request.client else None,
    )
    return TemperatureCorrectionOut.model_validate(correction)


@router.get(
    "/temperature/{record_id}/corrections",
    response_model=list[TemperatureCorrectionOut],
)
def list_temperature_corrections(
    record_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TemperatureCorrectionOut]:
    if TemperatureRepository(db).get(record_id) is None:
        raise HTTPException(status_code=404, detail="Temperature record not found.")
    return [
        TemperatureCorrectionOut.model_validate(item)
        for item in TemperatureRepository(db).corrections(record_id)
    ]


@router.post("/temperature/merge", response_model=TemperatureRecordDetail)
def merge_temperature_records(
    payload: TemperatureMergeRequest,
    request: Request,
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> TemperatureRecordDetail:
    merged = temperature_service.merge_temperature_records(
        db,
        record_ids=payload.record_ids,
        user=current_user,
        ip_address=request.client.host if request.client else None,
    )
    return _detail(db, merged)


@router.get("/temperature/{record_id}/export")
def export_temperature_record(
    record_id: str,
    request: Request,
    format: str = Query(default="json", pattern="^(json|csv)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    record = TemperatureRepository(db).get(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Temperature record not found.")
    content, media_type, filename = temperature_service.export_temperature(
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
