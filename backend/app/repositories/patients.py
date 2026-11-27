from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.patient import Encounter, Patient


class PatientRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get(self, patient_id: str) -> Patient | None:
        return self.db.get(Patient, patient_id)

    def get_by_code(self, code: str) -> Patient | None:
        return self.db.scalar(select(Patient).where(Patient.patient_code == code))

    def list_all(self, offset: int = 0, limit: int = 100) -> list[Patient]:
        return list(
            self.db.scalars(
                select(Patient).order_by(Patient.created_at.desc()).offset(offset).limit(limit)
            )
        )

    def count(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(Patient)) or 0)

    def add(self, patient: Patient) -> Patient:
        self.db.add(patient)
        self.db.flush()
        return patient

    def list_encounters(self, patient_id: str) -> list[Encounter]:
        return list(
            self.db.scalars(
                select(Encounter)
                .where(Encounter.patient_id == patient_id)
                .order_by(Encounter.created_at.desc())
            )
        )

    def get_encounter(self, encounter_id: str) -> Encounter | None:
        return self.db.get(Encounter, encounter_id)
