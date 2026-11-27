from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.enums import Role
from app.models.patient import Encounter, Patient
from app.models.user import User
from app.repositories.patients import PatientRepository
from app.schemas import (
    EncounterCreate,
    EncounterOut,
    PatientCreate,
    PatientOut,
    PatientUpdate,
)
from app.security.deps import get_current_user, require_roles
from app.services import audit_service

router = APIRouter(prefix="/patients", tags=["patients"])

WRITE_ROLES = (Role.ADMIN, Role.RESEARCHER)


@router.get("", response_model=list[PatientOut])
def list_patients(
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=200),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PatientOut]:
    return [PatientOut.model_validate(p) for p in PatientRepository(db).list_all(offset, limit)]


@router.post("", response_model=PatientOut, status_code=201)
def create_patient(
    payload: PatientCreate,
    request: Request,
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> PatientOut:
    repo = PatientRepository(db)
    if repo.get_by_code(payload.patient_code):
        raise HTTPException(status_code=409, detail="Patient code already exists.")
    patient = repo.add(
        Patient(
            patient_code=payload.patient_code,
            name=payload.name,
            gender=payload.gender,
            birth_date=payload.birth_date,
            note=payload.note,
        )
    )
    audit_service.record(
        db,
        action="patient_created",
        actor=current_user,
        entity_type="patient",
        entity_id=patient.id,
        detail={"patient_code": payload.patient_code},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(patient)
    return PatientOut.model_validate(patient)


@router.get("/{patient_id}", response_model=PatientOut)
def get_patient(
    patient_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PatientOut:
    patient = PatientRepository(db).get(patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    return PatientOut.model_validate(patient)


@router.patch("/{patient_id}", response_model=PatientOut)
def update_patient(
    patient_id: str,
    payload: PatientUpdate,
    current_user: User = Depends(require_roles(*WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> PatientOut:
    patient = PatientRepository(db).get(patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    for field in ("name", "gender", "birth_date", "note"):
        value = getattr(payload, field)
        if value is not None:
            setattr(patient, field, value)
    db.commit()
    db.refresh(patient)
    return PatientOut.model_validate(patient)


@router.get("/{patient_id}/encounters", response_model=list[EncounterOut])
def list_encounters(
    patient_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EncounterOut]:
    if PatientRepository(db).get(patient_id) is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    return [
        EncounterOut.model_validate(e) for e in PatientRepository(db).list_encounters(patient_id)
    ]


@router.post("/encounters", response_model=EncounterOut, status_code=201)
def create_encounter(
    payload: EncounterCreate,
    _: User = Depends(require_roles(*WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> EncounterOut:
    if PatientRepository(db).get(payload.patient_id) is None:
        raise HTTPException(status_code=404, detail="Patient not found.")
    encounter = Encounter(
        patient_id=payload.patient_id,
        encounter_code=payload.encounter_code,
        encounter_type=payload.encounter_type,
        department=payload.department,
        admitted_at=payload.admitted_at,
        discharged_at=payload.discharged_at,
    )
    db.add(encounter)
    db.commit()
    db.refresh(encounter)
    return EncounterOut.model_validate(encounter)
