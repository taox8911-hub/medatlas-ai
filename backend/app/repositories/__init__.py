from app.repositories.documents import DocumentRepository
from app.repositories.ecg import ECGRepository
from app.repositories.imaging import ImagingRepository
from app.repositories.patients import PatientRepository
from app.repositories.reviews import ReviewRepository
from app.repositories.tasks import TaskRepository
from app.repositories.temperature import TemperatureRepository
from app.repositories.users import UserRepository

__all__ = [
    "DocumentRepository",
    "ECGRepository",
    "ImagingRepository",
    "PatientRepository",
    "ReviewRepository",
    "TaskRepository",
    "TemperatureRepository",
    "UserRepository",
]
