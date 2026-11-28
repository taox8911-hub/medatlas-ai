from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import Role


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --------------------------------------------------------------------------
# auth / users
# --------------------------------------------------------------------------
class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class UserOut(ORMModel):
    id: str
    username: str
    email: str | None
    full_name: str
    role: str
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    password: str = Field(min_length=8, max_length=72)
    email: str | None = Field(default=None, max_length=255)
    full_name: str = Field(default="", max_length=128)
    role: Role = Role.VIEWER


class UserUpdate(BaseModel):
    email: str | None = None
    full_name: str | None = None
    role: Role | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=72)


# --------------------------------------------------------------------------
# patients
# --------------------------------------------------------------------------
class PatientCreate(BaseModel):
    patient_code: str = Field(min_length=1, max_length=64)
    name: str | None = Field(default=None, max_length=128)
    gender: str | None = Field(default=None, max_length=16)
    birth_date: date | None = None
    note: str | None = None


class PatientUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=128)
    gender: str | None = Field(default=None, max_length=16)
    birth_date: date | None = None
    note: str | None = None


class PatientOut(ORMModel):
    id: str
    patient_code: str
    name: str | None
    gender: str | None
    birth_date: date | None
    note: str | None
    created_at: datetime


class EncounterCreate(BaseModel):
    patient_id: str
    encounter_code: str = Field(min_length=1, max_length=64)
    encounter_type: str | None = Field(default=None, max_length=32)
    department: str | None = Field(default=None, max_length=64)
    admitted_at: datetime | None = None
    discharged_at: datetime | None = None


class EncounterOut(ORMModel):
    id: str
    patient_id: str
    encounter_code: str
    encounter_type: str | None
    department: str | None
    admitted_at: datetime | None
    discharged_at: datetime | None
    created_at: datetime


# --------------------------------------------------------------------------
# documents / OCR
# --------------------------------------------------------------------------
class DocumentPageOut(ORMModel):
    page_number: int
    width: int
    height: int
    has_text_layer: bool
    render_dpi: int


class TaskSummary(ORMModel):
    id: str
    document_id: str
    status: str
    engine: str
    progress: int
    error_message: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class ReviewSummary(ORMModel):
    id: str
    document_id: str
    ocr_task_id: str
    status: str
    priority: int
    assigned_to: str | None
    decided_by: str | None
    decided_at: datetime | None
    note: str | None = None
    created_at: datetime
    updated_at: datetime


class DocumentOut(ORMModel):
    id: str
    patient_id: str | None
    encounter_id: str | None
    original_filename: str
    content_type: str
    size_bytes: int
    sha256: str
    page_count: int
    document_type: str
    status: str
    error_message: str | None
    created_by: str | None
    created_at: datetime
    updated_at: datetime


class DocumentDetail(DocumentOut):
    pages: list[DocumentPageOut] = []
    latest_task: TaskSummary | None = None
    review_task: ReviewSummary | None = None


class OCRExtractRequest(BaseModel):
    engine: Literal["rapidocr", "auto"] = "auto"
    min_text_chars: int | None = Field(default=None, ge=0, le=100000)
    render_dpi: int | None = Field(default=None, ge=72, le=400)


class BlockSource(BaseModel):
    page_number: int
    region_id: str
    extraction_method: str


class OCRBlockOut(BaseModel):
    block_id: str
    type: str
    text: str
    normalized_text: str
    bbox: list[float]
    confidence: float | None
    source: BlockSource
    metadata: dict[str, Any] = {}


class OCRResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    task_id: str
    document_id: str
    page_number: int
    blocks: list[dict[str, Any]]
    raw_text: str
    engine: str
    engine_version: str | None
    text_source: str
    processing_ms: int
    warnings: list[str]
    result_metadata: dict[str, Any]
    created_at: datetime


class TaskDetail(TaskSummary):
    options: dict[str, Any]
    celery_task_id: str | None
    results: list[OCRResultOut] = []


# --------------------------------------------------------------------------
# reviews
# --------------------------------------------------------------------------
class RevisionCreate(BaseModel):
    result_id: str
    page_number: int = Field(ge=1)
    block_id: str
    field_path: str = "text"
    original_value: str | None = None
    revised_value: str | None = None
    reason: str | None = None


class RevisionOut(ORMModel):
    id: str
    review_task_id: str
    result_id: str
    page_number: int
    block_id: str
    field_path: str
    original_value: str | None
    revised_value: str | None
    reason: str | None
    revised_by: str | None
    created_at: datetime


class ReviewOut(ReviewSummary):
    document: DocumentOut | None = None
    revisions: list[RevisionOut] = []


class ReviewDecision(BaseModel):
    note: str | None = Field(default=None, max_length=2000)


class ReviewCreate(BaseModel):
    document_id: str
    ocr_task_id: str
    priority: int = Field(default=0, ge=0, le=100)
    assigned_to: str | None = None


# --------------------------------------------------------------------------
# ECG
# --------------------------------------------------------------------------
class ECGProcessRequest(BaseModel):
    page_number: int = Field(default=1, ge=1)
    paper_speed_mm_s: float | None = Field(default=None, ge=1, le=100)
    gain_mm_mv: float | None = Field(default=None, ge=1, le=100)
    small_grid_px: float | None = Field(default=None, ge=1, le=50)
    allow_uncorrected: bool = True


class ECGRecordOut(ORMModel):
    id: str
    document_id: str
    page_number: int
    status: str
    options: dict[str, Any]
    leads_count: int
    heart_rate_bpm: float | None
    engine: str
    algorithm_version: str | None
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ECGRecordDetail(ECGRecordOut):
    report: dict[str, Any] | None = None


# --------------------------------------------------------------------------
# temperature / vital-sign charts
# --------------------------------------------------------------------------
class TemperatureProcessRequest(BaseModel):
    page_number: int = Field(default=1, ge=1)
    temperature_min_c: float = Field(default=35.0, ge=25, le=45)
    temperature_max_c: float = Field(default=42.0, ge=30, le=50)
    pulse_min_bpm: float = Field(default=40.0, ge=0, le=250)
    pulse_max_bpm: float = Field(default=140.0, ge=20, le=300)
    respiration_min: float = Field(default=10.0, ge=0, le=100)
    respiration_max: float = Field(default=40.0, ge=1, le=100)
    pain_min: float = Field(default=0.0, ge=0, le=10)
    pain_max: float = Field(default=10.0, ge=1, le=10)
    measurement_type_override: Literal["axillary", "oral", "rectal", "tympanic"] | None = None


class TemperatureCorrectionCreate(BaseModel):
    series: Literal["temperature", "pulse", "respiration", "pain"]
    point_index: int = Field(ge=0)
    revised_value: float
    reason: str | None = Field(default=None, max_length=2000)


class TemperatureCorrectionOut(ORMModel):
    id: str
    record_id: str
    series: str
    point_index: int
    timestamp: str | None
    original_value: float
    revised_value: float
    reason: str | None
    corrected_by: str | None
    created_at: datetime


class TemperatureRecordOut(ORMModel):
    id: str
    document_id: str
    page_number: int
    status: str
    options: dict[str, Any]
    measurement_type: str | None
    series_count: int
    engine: str
    algorithm_version: str | None
    error_message: str | None
    started_at: datetime | None
    finished_at: datetime | None
    created_at: datetime
    updated_at: datetime


class TemperatureRecordDetail(TemperatureRecordOut):
    report: dict[str, Any] | None = None
    corrections: list[TemperatureCorrectionOut] = []


class TemperatureMergeRequest(BaseModel):
    record_ids: list[str] = Field(min_length=2, max_length=20)


# --------------------------------------------------------------------------
# medical imaging
# --------------------------------------------------------------------------
class ImagingInstanceOut(ORMModel):
    id: str
    series_id: str
    sop_instance_uid: str
    instance_number: int | None
    rows: int | None
    columns: int | None
    photometric_interpretation: str | None
    bits_allocated: int | None
    transfer_syntax_uid: str | None
    size_bytes: int
    sha256: str
    anonymized: bool
    orthanc_instance_id: str | None
    warnings: list[str]
    created_at: datetime


class ImagingSeriesOut(ORMModel):
    id: str
    study_id: str
    series_instance_uid: str
    series_number: int | None
    modality: str | None
    body_part: str | None
    description: str | None
    instance_count: int
    created_at: datetime


class ImagingStudyOut(ORMModel):
    id: str
    patient_id: str | None
    study_instance_uid: str
    study_date: str | None
    description: str | None
    modality: str | None
    patient_hash: str | None
    orthanc_id: str | None
    created_by: str | None
    created_at: datetime


class ImagingStudyDetail(ImagingStudyOut):
    series: list[ImagingSeriesOut] = []
    viewer_url: str | None = None


class ImagingUploadResult(BaseModel):
    study: ImagingStudyOut
    series: ImagingSeriesOut
    instance: ImagingInstanceOut
    created: bool
    warnings: list[str] = []


class OrthancStatus(BaseModel):
    configured: bool
    enabled: bool
    available: bool | None = None
    url: str | None = None
    error: str | None = None
    system: dict[str, Any] | None = None


class ModelRegistryOut(ORMModel):
    id: str
    name: str
    task_type: str
    framework: str | None
    version: str | None
    source_url: str | None
    license: str | None
    checksum: str | None
    status: str
    description: str | None
    model_metadata: dict[str, Any]
    created_at: datetime


class ModelRegistryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    task_type: str = Field(min_length=1, max_length=64)
    framework: str = Field(default="monai", max_length=64)
    version: str | None = Field(default=None, max_length=64)
    source_url: str | None = Field(default=None, max_length=512)
    license: str | None = Field(default=None, max_length=128)
    description: str | None = None
    weight_path: str | None = Field(default=None, max_length=512)
    checksum: str | None = Field(default=None, max_length=128)
    metadata: dict[str, Any] = {}


class InferenceCreate(BaseModel):
    series_id: str
    model_id: str
    options: dict[str, Any] = {}


class InferenceTaskOut(ORMModel):
    id: str
    series_id: str
    model_id: str | None
    status: str
    options: dict[str, Any]
    result: dict[str, Any] | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime


# --------------------------------------------------------------------------
# dashboard / system
# --------------------------------------------------------------------------
class DashboardStats(BaseModel):
    documents_total: int
    documents_by_status: dict[str, int]
    ocr_tasks_total: int
    ocr_tasks_by_status: dict[str, int]
    ecg_records_total: int = 0
    ecg_records_by_status: dict[str, int] = {}
    temperature_records_total: int = 0
    temperature_records_by_status: dict[str, int] = {}
    review_pending: int
    review_approved: int
    review_rejected: int
    patients_total: int
    gpu: dict[str, Any]
    services: dict[str, Any]
    generated_at: datetime


class FeatureStatus(BaseModel):
    key: str
    name: str
    status: Literal[
        "implemented_tested",
        "implemented_untested",
        "partial",
        "interface_only",
        "not_implemented",
        "blocked",
    ]
    detail: str
    endpoints: list[str] = []


class SystemInfo(BaseModel):
    app_name: str
    version: str
    environment: str
    python_version: str
    platform: str
    database: str
    storage_backend: str
    task_dispatcher: str
    gpu: dict[str, Any]
    ocr: dict[str, Any]
    features: list[FeatureStatus]
    generated_at: datetime


class AuditLogOut(ORMModel):
    id: str
    actor_id: str | None
    actor_username: str | None
    action: str
    entity_type: str | None
    entity_id: str | None
    detail: dict[str, Any]
    ip_address: str | None
    created_at: datetime


class PaginatedResponse(BaseModel):
    items: list[Any]
    total: int
    page: int
    page_size: int
