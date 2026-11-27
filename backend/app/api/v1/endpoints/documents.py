from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.enums import Role
from app.models.user import User
from app.repositories.documents import DocumentRepository
from app.schemas import (
    DocumentDetail,
    DocumentOut,
    OCRExtractRequest,
    TaskSummary,
)
from app.security.deps import get_current_user, require_roles
from app.services import document_service

router = APIRouter(prefix="/documents", tags=["documents"])

WRITE_ROLES = (Role.ADMIN, Role.RESEARCHER)


async def _read_upload(file: UploadFile) -> bytes:
    limit = settings.max_upload_bytes
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await file.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise HTTPException(
                status_code=413,
                detail=f"File exceeds the {settings.max_upload_mb} MB upload limit.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("", response_model=DocumentOut, status_code=201)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    patient_id: str | None = Form(default=None),
    encounter_id: str | None = Form(default=None),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> DocumentOut:
    if not file.filename:
        raise HTTPException(status_code=422, detail="A filename is required.")
    data = await _read_upload(file)
    document = document_service.create_document(
        db,
        filename=file.filename,
        content_type=file.content_type or "application/octet-stream",
        data=data,
        user=current_user,
        patient_id=patient_id or None,
        encounter_id=encounter_id or None,
        ip_address=request.client.host if request.client else None,
    )
    return DocumentOut.model_validate(document)


@router.get("", response_model=list[DocumentOut])
def list_documents(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: str | None = Query(default=None),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DocumentOut]:
    documents = DocumentRepository(db).list_all(offset=offset, limit=limit, status=status)
    return [DocumentOut.model_validate(d) for d in documents]


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(
    document_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DocumentDetail:
    document = DocumentRepository(db).get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return DocumentDetail.model_validate(document_service.build_document_detail(db, document))


@router.delete("/{document_id}", status_code=204)
def delete_document(
    document_id: str,
    request: Request,
    current_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
) -> Response:
    document = DocumentRepository(db).get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    document_service.delete_document(
        db, document, current_user, ip=request.client.host if request.client else None
    )
    return Response(status_code=204)


@router.get("/{document_id}/pages/{page_number}/image")
def get_page_image(
    document_id: str,
    page_number: int,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    document = DocumentRepository(db).get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    content = document_service.get_page_image(db, document_id, page_number)
    return Response(
        content=content,
        media_type="image/png",
        headers={"Cache-Control": "private, max-age=300"},
    )


@router.get("/{document_id}/file")
def get_original_file(
    document_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    from app.storage import get_storage

    document = DocumentRepository(db).get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    try:
        content = get_storage().get_bytes(document.storage_key)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Original file is unavailable.") from exc
    filename = quote(document.original_filename)
    return Response(
        content=content,
        media_type=document.content_type,
        headers={
            "Content-Disposition": f"inline; filename*=UTF-8''{filename}",
            "Cache-Control": "private, max-age=300",
        },
    )


@router.post("/{document_id}/ocr", response_model=TaskSummary, status_code=201)
def start_ocr(
    document_id: str,
    payload: OCRExtractRequest,
    request: Request,
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> TaskSummary:
    from app.services.ocr_service import create_ocr_task

    document = DocumentRepository(db).get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    options = payload.model_dump(exclude_none=True)
    task = create_ocr_task(
        db,
        document,
        user=current_user,
        options=options,
        ip_address=request.client.host if request.client else None,
    )
    return TaskSummary.model_validate(task)


@router.get("/{document_id}/export")
def export_document(
    document_id: str,
    request: Request,
    format: str = Query(default="json", pattern="^(json|csv)$"),
    include_revisions: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    document = DocumentRepository(db).get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    content, media_type, filename = document_service.export_document(
        db,
        document,
        fmt=format,
        user=current_user,
        include_revisions=include_revisions,
        ip=request.client.host if request.client else None,
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
        },
    )
