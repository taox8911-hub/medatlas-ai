from __future__ import annotations

from enum import Enum


class Role(str, Enum):
    ADMIN = "admin"
    RESEARCHER = "researcher"
    REVIEWER = "reviewer"
    VIEWER = "viewer"


class DocumentStatus(str, Enum):
    UPLOADED = "uploaded"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ReviewStatus(str, Enum):
    PENDING = "pending"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class ModelStatus(str, Enum):
    REGISTERED = "registered"
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"


class AuditAction(str, Enum):
    LOGIN = "login"
    LOGIN_FAILED = "login_failed"
    LOGOUT = "logout"
    USER_CREATED = "user_created"
    USER_UPDATED = "user_updated"
    PATIENT_CREATED = "patient_created"
    PATIENT_UPDATED = "patient_updated"
    DOCUMENT_UPLOADED = "document_uploaded"
    DOCUMENT_DELETED = "document_deleted"
    OCR_TASK_CREATED = "ocr_task_created"
    OCR_TASK_FINISHED = "ocr_task_finished"
    ECG_TASK_CREATED = "ecg_task_created"
    ECG_TASK_FINISHED = "ecg_task_finished"
    ECG_EXPORTED = "ecg_exported"
    TEMPERATURE_TASK_CREATED = "temperature_task_created"
    TEMPERATURE_TASK_FINISHED = "temperature_task_finished"
    TEMPERATURE_EXPORTED = "temperature_exported"
    TEMPERATURE_CORRECTED = "temperature_corrected"
    TEMPERATURE_MERGED = "temperature_merged"
    DICOM_UPLOADED = "dicom_uploaded"
    IMAGING_MODEL_REGISTERED = "imaging_model_registered"
    IMAGING_INFERENCE_REQUESTED = "imaging_inference_requested"
    IMAGING_INFERENCE_FINISHED = "imaging_inference_finished"
    REVIEW_APPROVED = "review_approved"
    REVIEW_REJECTED = "review_rejected"
    FIELD_REVISED = "field_revised"
    EXPORTED = "exported"
