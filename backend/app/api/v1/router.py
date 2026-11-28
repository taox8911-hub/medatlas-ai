from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    dashboard,
    documents,
    ecg,
    imaging,
    patients,
    reviews,
    system,
    tasks,
    temperature,
    users,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(patients.router)
api_router.include_router(documents.router)
api_router.include_router(tasks.router)
api_router.include_router(reviews.router)
api_router.include_router(dashboard.router)
api_router.include_router(system.router)
api_router.include_router(ecg.router)
api_router.include_router(temperature.router)
api_router.include_router(imaging.router)
