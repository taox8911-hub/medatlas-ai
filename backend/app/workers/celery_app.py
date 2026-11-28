from __future__ import annotations

from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "medatlas",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=60 * 30,
    task_soft_time_limit=60 * 25,
    worker_prefetch_multiplier=1,
    task_routes={
        "medatlas.ocr": {"queue": "ocr"},
        "medatlas.ecg": {"queue": "ecg"},
        "medatlas.chart": {"queue": "chart"},
        "medatlas.imaging": {"queue": "imaging"},
        "medatlas.torch.health": {"queue": "imaging"},
    },
)
