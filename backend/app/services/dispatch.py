"""Task dispatch: local thread pool for development, Celery for deployments."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Protocol

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class TaskDispatcher(Protocol):
    def dispatch_ocr(self, task_id: str) -> str | None: ...

    def dispatch_ecg(self, record_id: str) -> str | None: ...

    def dispatch_chart(self, record_id: str) -> str | None: ...

    def dispatch_imaging(self, task_id: str) -> str | None: ...


class LocalDispatcher:
    """Run OCR and ECG jobs in a background thread inside the API process.

    Intended for development and tests only; production compose files use the
    Celery dispatcher so that inference runs in isolated worker containers.
    """

    def __init__(self) -> None:
        self._executor = ThreadPoolExecutor(
            max_workers=settings.local_worker_threads, thread_name_prefix="analysis-local"
        )

    def dispatch_ocr(self, task_id: str) -> str | None:
        from app.services.ocr_service import execute_ocr_task

        self._executor.submit(execute_ocr_task, task_id)
        return f"local:{task_id}"

    def dispatch_ecg(self, record_id: str) -> str | None:
        from app.services.ecg_service import execute_ecg_record

        self._executor.submit(execute_ecg_record, record_id)
        return f"local:{record_id}"

    def dispatch_chart(self, record_id: str) -> str | None:
        from app.services.temperature_service import execute_temperature_record

        self._executor.submit(execute_temperature_record, record_id)
        return f"local:{record_id}"

    def dispatch_imaging(self, task_id: str) -> str | None:
        from app.services.imaging_tasks import execute_imaging_inference

        self._executor.submit(execute_imaging_inference, task_id)
        return f"local:{task_id}"


class CeleryDispatcher:
    def dispatch_ocr(self, task_id: str) -> str | None:
        from app.workers.tasks import run_ocr_task

        result = run_ocr_task.apply_async(args=[task_id], queue="ocr")
        return result.id

    def dispatch_ecg(self, record_id: str) -> str | None:
        from app.workers.tasks import run_ecg_task

        result = run_ecg_task.apply_async(args=[record_id], queue="ecg")
        return result.id

    def dispatch_chart(self, record_id: str) -> str | None:
        from app.workers.tasks import run_chart_task

        result = run_chart_task.apply_async(args=[record_id], queue="chart")
        return result.id

    def dispatch_imaging(self, task_id: str) -> str | None:
        from app.workers.tasks import run_imaging_task

        result = run_imaging_task.apply_async(args=[task_id], queue="imaging")
        return result.id


_dispatcher: TaskDispatcher | None = None


def get_dispatcher() -> TaskDispatcher:
    global _dispatcher
    if _dispatcher is None:
        _dispatcher = (
            CeleryDispatcher() if settings.task_dispatcher == "celery" else LocalDispatcher()
        )
    return _dispatcher
