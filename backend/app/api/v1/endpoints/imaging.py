from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.enums import Role
from app.models.user import User
from app.repositories.imaging import ImagingRepository
from app.schemas import (
    ImagingInstanceOut,
    ImagingSeriesOut,
    ImagingStudyDetail,
    ImagingStudyOut,
    ImagingUploadResult,
    InferenceCreate,
    InferenceTaskOut,
    ModelRegistryCreate,
    ModelRegistryOut,
    OrthancStatus,
)
from app.security.deps import get_current_user, require_roles
from app.services import imaging_service

router = APIRouter(prefix="/imaging", tags=["imaging"])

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


@router.post("/dicom", response_model=ImagingUploadResult, status_code=201)
async def upload_dicom(
    request: Request,
    file: UploadFile = File(...),
    patient_id: str | None = Form(default=None),
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> ImagingUploadResult:
    if not file.filename:
        raise HTTPException(status_code=422, detail="A filename is required.")
    data = await _read_upload(file)
    result = imaging_service.ingest_dicom(
        db,
        data=data,
        filename=file.filename,
        user=current_user,
        patient_id=patient_id or None,
        ip_address=request.client.host if request.client else None,
    )
    return ImagingUploadResult(
        study=ImagingStudyOut.model_validate(result["study"]),
        series=ImagingSeriesOut.model_validate(result["series"]),
        instance=ImagingInstanceOut.model_validate(result["instance"]),
        created=result["created"],
        warnings=result["warnings"],
    )


@router.get("/studies", response_model=list[ImagingStudyOut])
def list_studies(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ImagingStudyOut]:
    return [
        ImagingStudyOut.model_validate(study)
        for study in ImagingRepository(db).studies(offset, limit)
    ]


@router.get("/studies/{study_id}", response_model=ImagingStudyDetail)
def get_study(
    study_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ImagingStudyDetail:
    study = ImagingRepository(db).study(study_id)
    if study is None:
        raise HTTPException(status_code=404, detail="Imaging study not found.")
    return ImagingStudyDetail.model_validate(imaging_service.study_detail(db, study))


@router.get("/studies/{study_id}/series", response_model=list[ImagingSeriesOut])
def list_series(
    study_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ImagingSeriesOut]:
    if ImagingRepository(db).study(study_id) is None:
        raise HTTPException(status_code=404, detail="Imaging study not found.")
    return [
        ImagingSeriesOut.model_validate(item)
        for item in ImagingRepository(db).series_for_study(study_id)
    ]


@router.get("/series/{series_id}/instances", response_model=list[ImagingInstanceOut])
def list_instances(
    series_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ImagingInstanceOut]:
    if ImagingRepository(db).series(series_id) is None:
        raise HTTPException(status_code=404, detail="Imaging series not found.")
    return [
        ImagingInstanceOut.model_validate(item)
        for item in ImagingRepository(db).instances_for_series(series_id)
    ]


@router.get("/instances/{instance_id}/preview")
def preview_instance(
    instance_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    instance = ImagingRepository(db).instance(instance_id)
    if instance is None:
        raise HTTPException(status_code=404, detail="Imaging instance not found.")
    content, _metadata = imaging_service.instance_preview(db, instance)
    return Response(
        content=content, media_type="image/png", headers={"Cache-Control": "private, max-age=300"}
    )


@router.get("/instances/{instance_id}/file")
def download_instance(
    instance_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    from app.storage import get_storage

    instance = ImagingRepository(db).instance(instance_id)
    if instance is None:
        raise HTTPException(status_code=404, detail="Imaging instance not found.")
    try:
        content = get_storage().get_bytes(instance.storage_key)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Stored DICOM object is unavailable.") from exc
    return Response(
        content=content,
        media_type="application/dicom",
        headers={
            "Content-Disposition": f'attachment; filename="{instance.sop_instance_uid}.dcm"',
        },
    )


@router.get("/orthanc/status", response_model=OrthancStatus)
def orthanc_status(_: User = Depends(get_current_user)) -> OrthancStatus:
    return OrthancStatus.model_validate(imaging_service.orthanc_status())


@router.get("/models", response_model=list[ModelRegistryOut])
def list_models(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ModelRegistryOut]:
    return [ModelRegistryOut.model_validate(model) for model in ImagingRepository(db).models()]


@router.post("/models", response_model=ModelRegistryOut, status_code=201)
def register_model(
    payload: ModelRegistryCreate,
    current_user: User = Depends(require_roles(Role.ADMIN)),
    db: Session = Depends(get_db),
) -> ModelRegistryOut:
    model = imaging_service.register_model(db, payload.model_dump(), user=current_user)
    return ModelRegistryOut.model_validate(model)


@router.get("/models/{model_id}/runtime")
def model_runtime(
    model_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    model = ImagingRepository(db).model(model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="Model not found.")
    return imaging_service.model_runtime(model)


@router.post("/inference", response_model=InferenceTaskOut, status_code=201)
def create_inference(
    payload: InferenceCreate,
    request: Request,
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> InferenceTaskOut:
    task = imaging_service.create_inference_task(
        db,
        series_id=payload.series_id,
        model_id=payload.model_id,
        options=payload.options,
        user=current_user,
        ip_address=request.client.host if request.client else None,
    )
    return InferenceTaskOut.model_validate(task)


@router.get("/inference", response_model=list[InferenceTaskOut])
def list_inference(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[InferenceTaskOut]:
    from sqlalchemy import select

    from app.models.imaging import ImagingInferenceTask

    tasks = db.scalars(
        select(ImagingInferenceTask).order_by(ImagingInferenceTask.created_at.desc()).limit(100)
    ).all()
    return [InferenceTaskOut.model_validate(task) for task in tasks]


@router.get("/inference/{task_id}/overlay")
def inference_overlay(
    task_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    from app.storage import get_storage

    task = ImagingRepository(db).inference_task(task_id)
    if task is None or not task.result or not task.result.get("overlay_key"):
        raise HTTPException(status_code=404, detail="No inference overlay is available.")
    try:
        content = get_storage().get_bytes(task.result["overlay_key"])
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Stored overlay is unavailable.") from exc
    return Response(
        content=content, media_type="image/png", headers={"Cache-Control": "private, max-age=300"}
    )


@router.get("/inference/{task_id}/mask")
def inference_mask(
    task_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    from app.storage import get_storage

    task = ImagingRepository(db).inference_task(task_id)
    if task is None or not task.result or not task.result.get("mask_key"):
        raise HTTPException(status_code=404, detail="No inference mask is available.")
    try:
        content = get_storage().get_bytes(task.result["mask_key"])
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Stored mask is unavailable.") from exc
    return Response(
        content=content,
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="mask-{task_id}.npz"'},
    )


@router.get("/inference/{task_id}", response_model=InferenceTaskOut)
def get_inference(
    task_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InferenceTaskOut:
    task = ImagingRepository(db).inference_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Inference task not found.")
    return InferenceTaskOut.model_validate(task)
