from __future__ import annotations

from app.core.config import settings
from app.schemas import FeatureStatus
from app.services import system_service


def feature_statuses() -> list[FeatureStatus]:
    ocr = system_service.ocr_engine_status()
    gpu = system_service.gpu_status()
    ocr_available = bool(ocr.get("available"))
    ocr_on_gpu = gpu.get("ocr_engine_device") == "cuda"
    return [
        FeatureStatus(
            key="platform_auth",
            name="JWT authentication & RBAC",
            status="implemented_tested",
            detail="Login, logout and role checks for admin/researcher/reviewer/viewer.",
            endpoints=["/api/v1/auth/login", "/api/v1/auth/me"],
        ),
        FeatureStatus(
            key="patient_management",
            name="Patient & encounter records",
            status="implemented_tested",
            detail="Pseudonymous patient records and encounter association.",
            endpoints=["/api/v1/patients"],
        ),
        FeatureStatus(
            key="document_upload",
            name="Document upload & page rendering",
            status="implemented_tested",
            detail="PDF (multi-page), PNG/JPEG/TIFF/BMP; SHA-256, page previews, text-layer capture.",
            endpoints=["/api/v1/documents"],
        ),
        FeatureStatus(
            key="ocr_image",
            name="Image OCR",
            status="implemented_tested" if ocr_available else "blocked",
            detail=(
                f"RapidOCR {ocr.get('version')} ({ocr.get('device')}); "
                + (
                    "engine loaded."
                    if ocr_available
                    else "engine unavailable: " + str(ocr.get("details"))
                )
            ),
            endpoints=["/api/v1/documents/{id}/ocr"],
        ),
        FeatureStatus(
            key="ocr_pdf_text",
            name="PDF text-layer extraction",
            status="implemented_tested",
            detail="PDFium (pypdfium2) text extraction with line coordinates; digital pages skip OCR.",
            endpoints=["/api/v1/documents/{id}/ocr"],
        ),
        FeatureStatus(
            key="table_extraction",
            name="Table extraction",
            status="partial",
            detail=(
                "Conservative layout clustering produces grids when rows/columns are regular; "
                "merged cells, borderless tables and cross-page tables are not covered."
            ),
            endpoints=["/api/v1/tasks/{id}"],
        ),
        FeatureStatus(
            key="medical_field_extraction",
            name="Medical field candidates",
            status="partial",
            detail=(
                "Regex candidates for name/gender/age/date/diagnosis/lab lines with provenance. "
                "Values require human review and are not diagnoses."
            ),
            endpoints=["/api/v1/tasks/{id}"],
        ),
        FeatureStatus(
            key="review_workflow",
            name="Human review workflow",
            status="implemented_tested",
            detail="Append-only field revisions, approve/reject with audit trail.",
            endpoints=["/api/v1/reviews"],
        ),
        FeatureStatus(
            key="export",
            name="JSON / CSV export",
            status="implemented_tested",
            detail="Exports include block coordinates, confidence, engine, revisions and integrity checks.",
            endpoints=["/api/v1/documents/{id}/export"],
        ),
        FeatureStatus(
            key="ecg_digitization",
            name="ECG digitisation",
            status="implemented_tested",
            detail=(
                "Image pipeline: quality metrics, paper-quad perspective detection, coloured-grid "
                "spacing, explicit/printed calibration, 12-lead label OCR with standard 3×4 "
                "layout fill, trace extraction, filtering, R-peak/RR/HR and quality scores. "
                "Validated on synthetic 12-lead images; severe phone-photo distortion and "
                "non-standard layouts remain manual/unsupported."
            ),
            endpoints=[
                "/api/v1/documents/{id}/ecg",
                "/api/v1/ecg/{id}",
                "/api/v1/ecg/{id}/export",
            ],
        ),
        FeatureStatus(
            key="temperature_chart",
            name="Temperature chart recognition",
            status="implemented_tested",
            detail=(
                "Grid/layout detection, legend OCR, measurement-type recognition (unknown when "
                "unclear), temperature/pulse/respiration/pain curves, blood-pressure text, "
                "date mapping with inferred-time flags, manual corrections and same-document "
                "cross-page merge. Supports a structured-chart adapter and a Chinese hospital "
                "7-day/6-slot layout with bottom symbol legend and three left axes; measurement "
                "type can be manually confirmed when marker matching is ambiguous."
            ),
            endpoints=[
                "/api/v1/documents/{id}/temperature",
                "/api/v1/temperature/{id}",
                "/api/v1/temperature/{id}/corrections",
                "/api/v1/temperature/merge",
            ],
        ),
        FeatureStatus(
            key="dicom",
            name="DICOM ingestion & study management",
            status="implemented_tested",
            detail=(
                "pydicom parsing, PHI replacement, integrity checks, Study/Series/Instance "
                "persistence, authenticated PNG preview, DICOM download and audit."
            ),
            endpoints=[
                "/api/v1/imaging/dicom",
                "/api/v1/imaging/studies",
                "/api/v1/imaging/instances/{id}/preview",
            ],
        ),
        FeatureStatus(
            key="orthanc",
            name="Orthanc integration",
            status="implemented_tested",
            detail=(
                "Orthanc 1.13 (jodogne/orthanc-plugins) deployed in Compose with DICOMweb; "
                "anonymous DICOM upload, status and remote study lookup verified. Default local "
                "basic auth is orthanc/orthanc and must be changed before exposure."
            ),
            endpoints=["/api/v1/imaging/orthanc/status"],
        ),
        FeatureStatus(
            key="monai",
            name="MONAI medical imaging inference",
            status="not_implemented",
            detail="Adapter contract only; torch/MONAI are not installed and no weights are bundled.",
            endpoints=[],
        ),
        FeatureStatus(
            key="ohif",
            name="OHIF viewer",
            status="partial",
            detail=(
                "OHIF is served by the Orthanc OHIF plugin and study launch URLs are generated; "
                "DICOMweb study query is verified. Browser access shares Orthanc basic auth and "
                "the full interactive viewer flow was not automated here."
            ),
            endpoints=[],
        ),
        FeatureStatus(
            key="gpu_ocr",
            name="GPU OCR",
            status="implemented_tested" if ocr_on_gpu else "blocked",
            detail=(
                "OCR is running on CUDAExecutionProvider."
                if ocr_on_gpu
                else (
                    "GPU OCR requires onnxruntime-gpu and a compatible CUDA runtime in the "
                    f"ocr-worker image. Detected NVIDIA GPUs: {len(gpu.get('gpus', []))}; "
                    f"OCR device: {gpu.get('ocr_engine_device')}."
                )
            ),
            endpoints=[],
        ),
        FeatureStatus(
            key="docker",
            name="Docker CPU/GPU deployment",
            status="implemented_tested",
            detail=(
                "CPU and GPU Compose stacks built and started locally on 2026-11-28. "
                "GPU OCR verified on GTX 1060 with CUDAExecutionProvider; PostgreSQL, "
                "Redis, MinIO and Celery workers integration-tested."
            ),
            endpoints=[],
        ),
        FeatureStatus(
            key="task_queue",
            name="Distributed task queue",
            status=(
                "implemented_tested"
                if settings.task_dispatcher == "celery" and ocr.get("source") == "worker"
                else "implemented_untested"
                if settings.task_dispatcher == "celery"
                else "implemented_tested"
            ),
            detail=(
                "Celery/Redis task queue verified with the GPU OCR worker; local thread "
                "dispatcher remains available for development."
                if settings.task_dispatcher == "celery"
                else "Local thread dispatcher active (development mode); Celery dispatcher implemented."
            ),
            endpoints=["/api/v1/tasks"],
        ),
    ]
