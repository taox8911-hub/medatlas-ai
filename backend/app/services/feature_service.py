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
            status="interface_only",
            detail=(
                "Calibration, trace digitisation, filtering and R-peak primitives are implemented "
                "and unit-tested on synthetic signals. Image-level lead segmentation and the "
                "end-to-end ECG workstation are not implemented."
            ),
            endpoints=[],
        ),
        FeatureStatus(
            key="temperature_chart",
            name="Temperature chart recognition",
            status="interface_only",
            detail="Axis calibration helpers and data contracts exist; chart parsing is not implemented.",
            endpoints=[],
        ),
        FeatureStatus(
            key="dicom",
            name="DICOM metadata & anonymisation",
            status="implemented_tested",
            detail="pydicom parsing, PHI replacement, integrity checks; no imaging API or viewer yet.",
            endpoints=[],
        ),
        FeatureStatus(
            key="orthanc",
            name="Orthanc integration",
            status="partial",
            detail="REST client implemented and mock-tested; not deployed or wired into the API.",
            endpoints=[],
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
            status="not_implemented",
            detail="Planned for Phase 5.",
            endpoints=[],
        ),
        FeatureStatus(
            key="gpu_ocr",
            name="GPU OCR",
            status="blocked",
            detail=(
                "GPU OCR requires onnxruntime-gpu and a compatible CUDA runtime in the ocr-worker "
                f"image. Detected NVIDIA GPUs: {len(gpu.get('gpus', []))}; OCR device: "
                f"{gpu.get('ocr_engine_device')}."
                if not ocr_on_gpu
                else "OCR is running on CUDAExecutionProvider."
            ),
            endpoints=[],
        ),
        FeatureStatus(
            key="docker",
            name="Docker CPU/GPU deployment",
            status="implemented_untested",
            detail=(
                "Compose files and Dockerfiles are provided; the local Docker daemon was not "
                "running during this build, so image builds are unverified here."
            ),
            endpoints=[],
        ),
        FeatureStatus(
            key="task_queue",
            name="Distributed task queue",
            status=(
                "implemented_untested"
                if settings.task_dispatcher == "celery"
                else "implemented_tested"
            ),
            detail=(
                "Celery/Redis dispatcher configured; requires running Redis and worker."
                if settings.task_dispatcher == "celery"
                else "Local thread dispatcher active (development mode); Celery dispatcher implemented."
            ),
            endpoints=["/api/v1/tasks"],
        ),
    ]
