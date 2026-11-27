from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import Role, TaskStatus
from app.models.user import User
from app.repositories.tasks import TaskRepository
from app.schemas import OCRResultOut, TaskDetail, TaskSummary
from app.security.deps import get_current_user, require_roles

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=list[TaskSummary])
def list_tasks(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: str | None = Query(default=None),
    document_id: str | None = Query(default=None),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskSummary]:
    tasks = TaskRepository(db).list_all(
        offset=offset, limit=limit, status=status, document_id=document_id
    )
    return [TaskSummary.model_validate(t) for t in tasks]


@router.get("/{task_id}", response_model=TaskDetail)
def get_task(
    task_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskDetail:
    repo = TaskRepository(db)
    task = repo.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    results = repo.results(task_id)
    return TaskDetail(
        id=task.id,
        document_id=task.document_id,
        status=task.status,
        engine=task.engine,
        progress=task.progress,
        error_message=task.error_message,
        created_at=task.created_at,
        started_at=task.started_at,
        finished_at=task.finished_at,
        options=task.options or {},
        celery_task_id=task.celery_task_id,
        results=[OCRResultOut.model_validate(r) for r in results],
    )


@router.get("/{task_id}/results", response_model=list[OCRResultOut])
def list_results(
    task_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OCRResultOut]:
    if TaskRepository(db).get(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    return [OCRResultOut.model_validate(r) for r in TaskRepository(db).results(task_id)]


@router.get("/results/{result_id}", response_model=OCRResultOut)
def get_result(
    result_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OCRResultOut:
    result = TaskRepository(db).result(result_id)
    if result is None:
        raise HTTPException(status_code=404, detail="OCR result not found.")
    return OCRResultOut.model_validate(result)


@router.post("/{task_id}/cancel", response_model=TaskSummary)
def cancel_task(
    task_id: str,
    _: User = Depends(require_roles(Role.ADMIN, Role.RESEARCHER)),
    db: Session = Depends(get_db),
) -> TaskSummary:
    task = TaskRepository(db).get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    if task.status != TaskStatus.QUEUED.value:
        raise HTTPException(
            status_code=409,
            detail="Only queued tasks can be cancelled; a running inference cannot be interrupted safely.",
        )
    task.status = TaskStatus.CANCELLED.value
    db.commit()
    db.refresh(task)
    return TaskSummary.model_validate(task)
