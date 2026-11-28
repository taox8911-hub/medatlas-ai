# Project Status

**Version:** 0.1.0
**Updated:** 2026-11-28
**Milestone:** Phase 0–2 OCR closed loop + Phase 3 ECG MVP; Phase 4–5 pending

This file is the authoritative status list. A feature is only marked
`implemented_tested` when a real implementation exists and automated tests
verify its business output. "Interface exists" is never reported as complete.

## Status legend

| Status | Meaning |
| --- | --- |
| `implemented_tested` | Real implementation, automated tests pass |
| `implemented_untested` | Implemented but not verified in this environment |
| `partial` | Working subset with documented gaps |
| `interface_only` | Contracts/types/algorithm primitives exist, end-to-end feature does not |
| `not_implemented` | Not built |
| `blocked` | Depends on unavailable hardware/service/credentials |

## Platform

| Area | Status | Evidence / limitation |
| --- | --- | --- |
| Repository and licensing | `implemented_tested` | Apache-2.0, third-party and model license inventories |
| Configuration management | `implemented_tested` | pydantic-settings, `.env.example`, production secret validation |
| Logging with PHI redaction | `implemented_tested` | Basic name/MRN redaction filter; not a complete de-identification engine |
| JWT authentication | `implemented_tested` | `backend/tests/test_health_auth.py` |
| RBAC (admin/researcher/reviewer/viewer) | `implemented_tested` | Upload/review/user-management permission tests |
| User management | `implemented_tested` | Admin-only create/update |
| Patient & encounter records | `implemented_tested` | Pseudonymous `patient_code`; encounter link |
| Document upload & validation | `implemented_tested` | Extension + magic validation, SHA-256, size limit, page rendering |
| File storage abstraction | `implemented_tested` | Local backend tested; MinIO implementation present, not integration-tested |
| Database schema & migrations | `implemented_tested` | SQLAlchemy models + Alembic initial migration executed on SQLite |
| Audit log | `implemented_tested` | Login, upload, task, revision, decision, export |
| Task dispatch abstraction | `implemented_tested` | Local thread dispatcher tested; Celery/Redis exercised end-to-end with the Docker GPU OCR worker |
| Dashboard statistics | `implemented_tested` | Real SQL aggregates + live GPU/service probes |
| GPU / provider detection | `implemented_tested` | Host probes plus Celery worker health tasks for OCR and torch; reports actual ONNX Runtime session providers and the torch/CUDA runtime that runs imaging, no capability inflation |
| Docker CPU/GPU stack | `implemented_tested` | Built and started locally 2026-11-28; PostgreSQL/Redis/MinIO/Celery integration exercised; GPU OCR and GPU TorchScript imaging inference verified |
| CI workflows | `implemented_untested` | Workflow files provided; not executed (repository not pushed) |

## OCR and document intelligence

| Capability | Status | Evidence / limitation |
| --- | --- | --- |
| Image OCR (PNG/JPEG/TIFF/BMP) | `implemented_tested` | `test_image_ocr_runs_real_model` runs PP-OCRv4 ONNX on a synthetic image (`@pytest.mark.ocr`) |
| GPU OCR | `implemented_tested` | Docker GPU worker: ONNX Runtime session providers `CUDAExecutionProvider`; image OCR 8/8 lines, mean confidence 0.955; audit `device=cuda` |
| PDF text-layer extraction | `implemented_tested` | PDFium char boxes → lines → bbox; digital pages skip OCR |
| Multi-page PDF / multi-frame TIFF | `implemented_tested` | `test_pdf_pages_and_text_layer`, `test_multipage_tiff_is_preserved` |
| Page preview images | `implemented_tested` | Rendered to PNG, served with authentication |
| Structured OCR blocks + provenance | `implemented_tested` | Original/normalized text, page, bbox, confidence, source region, method, engine version |
| Table extraction | `partial` | Regular grids via row/column clustering; merged cells, borderless and cross-page tables not covered |
| Medical field candidates | `partial` | Conservative regex candidates (name/gender/age/date/diagnosis/lab line) with block provenance; always `review_required` |
| Human review and append-only revisions | `implemented_tested` | Original never overwritten; export includes both `text` and `reviewed_text` |
| Approve / reject workflow | `implemented_tested` | Audit-logged, decided reviews cannot be revised further |
| JSON / CSV export | `implemented_tested` | Integrity verification before export; audit record |
| Localized medical terminology / NER | `not_implemented` | No medical NER model; regex is not clinical semantics |

## ECG

| Capability | Status | Evidence / limitation |
| --- | --- | --- |
| Grid calibration math | `implemented_tested` | 25/50 mm/s, 10 mm/mV, confidences, invalid input rejection |
| Image quality & perspective correction | `implemented_tested` | Blur/contrast metrics, paper-quad detection/warp, full-frame scans; phone photos not accuracy-validated |
| Grid detection & calibration | `implemented_tested` | Colour-mask projection spacing; explicit or printed speed/gain; fails when unconfirmed |
| Pixel trace → time/mV | `implemented_tested` | Dark-trace column extraction, gap interpolation, coverage guard |
| Filtering / baseline / quality | `implemented_tested` | Zero-phase band-pass, 50 Hz notch, median baseline, quality score |
| R peak / RR / HR | `implemented_tested` | Synthetic 75 bpm signal within 4 bpm; no real ECG accuracy claim |
| 12-lead segmentation / labels | `implemented_tested` | OCR anchors + standard 3×4 layout fill; inferred labels flagged; non-standard layouts unsupported |
| Waveform extraction & artifact handling | `implemented_tested` | Clean synthetic scans; overlapping leads/annotations not fully handled |
| ECG API / workstation / export | `implemented_tested` | Celery task, DB record, ECharts workstation, JSON/CSV/NPZ; WFDB pending |
| Phone-photo robustness / clinical accuracy | `not_implemented` | No real-photo validation or clinical accuracy claim |

## Temperature / vital-sign charts

| Capability | Status |
| --- | --- |
| Grid/layout and axis-range calibration | `implemented_tested` — chart grid via long-line detection; explicit ranges + OCR temperature labels |
| Legend OCR and colour swatch mapping | `implemented_tested` — RapidOCR + nearest coloured swatch |
| Measurement type recognition (`unknown` fallback) | `implemented_tested` |
| Temperature / pulse / respiration / pain curves | `implemented_tested` — synthetic structured charts |
| Blood-pressure text extraction | `implemented_tested` — `\d+/\d+` with timestamp association |
| Date/time association and inferred timestamps | `implemented_tested` — inferred values flagged |
| Manual point corrections | `implemented_tested` — append-only DB records and API |
| Same-document cross-page merge | `implemented_tested` — timestamps sorted, conflicts warned |
| Real scans / rotated photos | `not_implemented` — no accuracy claim. The target Chinese hospital layout is supported through a dedicated adapter. |

## Medical imaging

| Capability | Status | Evidence / limitation |
| --- | --- | --- |
| DICOM metadata parsing | `implemented_tested` | Synthetic CT dataset; integrity and required tags |
| DICOM PHI replacement | `implemented_tested` | Replaces patient/institution tags; **not** validated against PS3.15 full profile |
| DICOM upload API / Study-Series-Instance persistence | `implemented_tested` | Upload, anonymised storage, list/detail, preview, DICOM download, audit |
| Orthanc REST client | `implemented_tested` | Orthanc 1.13 + DICOMweb deployed in Compose; anonymised upload/status/study query verified |
| OHIF Viewer | `implemented_untested` | Served by Orthanc OHIF plugin; DICOMweb and launch URL verified, interactive load not automated (shared basic auth) |
| TorchScript segmentation inference | `implemented_tested` | Synthetic module runs through local tests and Docker Celery worker on CPU and CUDA; no clinical weights bundled |
| Segmentation overlay / mask storage | `implemented_tested` | Real output stored as PNG overlay + NPZ mask; endpoints tested; synthetic test model only |

## Frontend

| Area | Status | Evidence |
| --- | --- | --- |
| Login / session persistence / 401 handling | `implemented_tested` | Browser login verified; component tests + strict type check |
| Dashboard with real stats | `implemented_tested` | Uses `/dashboard/stats`; browser verified live GPU/OCR status |
| Document upload/list/OCR | `implemented_tested` | Browser upload with auto-OCR verified; API E2E tests |
| Document workspace (image + bbox overlay, blocks, edits) | `implemented_tested` | Browser verified image/bbox, block selection, revision; Konva overlay |
| Review workstation | `implemented_tested` | Browser approval verified; list/API tests |
| Patient management | `implemented_tested` | Create/list; UI built and type-checked |
| System status page | `implemented_tested` | Real GPU/OCR/feature status |
| ECG / temperature / imaging pages | `implemented_tested` | ECG, temperature and DICOM workstations; imaging tasks, overlay and mask download; inference requires operator-supplied weights |
| i18n | `partial` | Chinese-first; shell/common strings have EN dictionary; pages not fully translated |
| E2E browser automation (Playwright) | `not_implemented` | Manual browser verification only; automated browser CI pending |

## Verified environment

| Item | Value |
| --- | --- |
| OS | Windows (win32), Python 3.10.11 |
| CPU | local workstation (see `scripts/check_environment.py`) |
| GPU | NVIDIA GeForce GTX 1060 6GB (compute capability 6.1) |
| NVIDIA driver | 581.57 |
| Driver-reported CUDA | 13.0 |
| Local Python onnxruntime | 1.23.2 CPU (`AzureExecutionProvider`, `CPUExecutionProvider`) |
| Docker GPU worker | onnxruntime-gpu 1.23.2, providers: `TensorrtExecutionProvider`, `CUDAExecutionProvider`, `CPUExecutionProvider` |
| OCR inference device | **cuda** in the Docker GPU worker; CPU in the local development venv |
| GPU OCR verification | 2026-11-28, synthetic 2200x1500 image, 8 text lines, mean confidence 0.955 |
| PyTorch | 2.14.1+cu126 in the local development venv; torch-worker image PyTorch 2.5.1 with CUDA 12.4 |
| Torch imaging worker | Docker `torch` profile verified CPU and CUDA (`NVIDIA GeForce GTX 1060 6GB`) |
| Docker | Docker Desktop 29.1.2 / Compose 2.40.3, running; CPU/GPU stack built and started |

> A detected GPU does not mean GPU inference. The Docker worker verifies
> `CUDAExecutionProvider` in the actual ONNX Runtime sessions, and refuses to
> report GPU if the session falls back to CPU.

## Test results (2026-11-28)

```text
python -m pytest -q
78 passed

cd frontend
npm test          -> 7 passed (2 files)
npm run typecheck -> passed
npm run lint      -> passed
npm run build     -> passed (dist generated)
ruff check        -> passed
ruff format --check -> passed
mypy backend/app  -> passed (67 files)
docker compose config -> valid (CPU and GPU override combinations)
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build -> started
scripts/smoke_test.py -> all checks passed against a live API

Docker GPU OCR (Celery worker, MinIO, PostgreSQL):
  session providers -> CUDAExecutionProvider
  image OCR         -> succeeded, 8/8 lines, mean confidence 0.955
  audit device      -> cuda

Docker ECG (Celery ecg-worker):
  12-lead synthetic image -> succeeded in ~4 s (CPU)
  report -> 12 leads, 75 bpm, 8 px small grid, JSON/CSV/NPZ export

Temperature chart (Celery chart-worker, synthetic structured chart):
  measurement type -> axillary
  4 series, 13 time columns; temperature/pulse values exact to fixture
  2 blood-pressure readings; correction and CSV export verified
  process time -> ~3.1 s (CPU)
  2-page merge -> 25 sorted points (unit/API tests)

Target Chinese hospital layout (de-identified sample, local validation):
  42 columns (7 days x 6 four-hour slots)
  temperature / pulse / respiration / pain extracted
  14 blood-pressure readings (date-level association)
  measurement type marker match ambiguous -> manual axillary confirmation

DICOM/imaging API (local tests):
  upload -> anonymised storage, Study/Series/Instance persisted
  duplicate SOP Instance -> idempotent response
  preview -> PNG from real pixel data; DICOM download -> anonymised bytes
  model registry -> inference rejected when adapter/weights are missing
  TorchScript pipeline -> task queued, succeeded, overlay PNG + mask NPZ served
  test model -> synthetic 1x1 convolution trace; not a clinical model

Orthanc/OHIF (Docker):
  Orthanc 1.13 + DICOMweb + OHIF -> available
  anonymised DICOM upload -> instance ID returned, no warnings
  DICOMweb /dicom-web/studies -> 200 with uploaded study
  OHIF launch URL -> generated .../ohif/viewer?StudyInstanceUIDs=...

TorchScript imaging worker (Docker Celery + PostgreSQL + MinIO):
  synthetic model -> registered in /app/models/weights, loaded by torch-worker
  CPU task   -> succeeded, 1 slice, positive_fraction 0.25
  CUDA task  -> succeeded, device=cuda, batch_size=1, empty_cache=true
  system/gpu -> medical_imaging=cuda, torch 2.5.1+cu124, GTX 1060, source=worker
  overlay -> 200 image/png; mask -> 200 application/octet-stream (NPZ)
  worker log -> medatlas.imaging succeeded in ~3.3 s (CPU) / ~3.6 s (CUDA)
```

Browser verification (manual, in-app Chromium): login as admin → dashboard →
upload synthetic PDF/image with auto-OCR → workspace with page image and bbox
overlay → candidate fields → select block → append revision → approve review.
The ECG workstation was also opened with a deep link and rendered the 12-lead
report, waveform chart and measurements. The Docker-hosted frontend showed
"OCR 实际设备：cuda". Application flows worked; Ant Design 6 deprecation
warnings remain in the console and do not affect behavior.

Automated browser E2E (Playwright) is still not implemented.

## Known limitations

1. The local development venv still uses CPU onnxruntime; GPU OCR is verified in the Docker GPU worker.
2. Local development uses SQLite and a thread dispatcher; production compose uses PostgreSQL/Redis/Celery.
3. Table extraction is heuristic and conservative; it can produce partial grids and must not be treated as complete table understanding.
4. Medical field extraction is regex-based and not a clinical NLP model.
5. PDF pages with non-zero rotation skip the text layer and fall back to OCR.
6. GPU OCR was verified on GTX 1060 with CUDA 12.4/cuDNN 9; other GPU/driver combinations still need validation.
7. DICOM de-identification is a helper, not a validated PS3.15 profile.
8. ECG is validated on synthetic/clean 12-lead scans only; real phone-photo
   distortion, non-colour grids and non-standard layouts are not accuracy-validated.
   Temperature charts are validated on synthetic structured charts and one
   de-identified target-hospital sample; other hospitals and rotated scans are not
   yet validated. Pulse and heart-rate markers are not separated, pain values can
   carry a glyph-baseline offset, and blood pressure is date-level only.
   Medical imaging supports DICOM ingest/browse/preview, Orthanc/DICOMweb/OHIF
   locally, and TorchScript segmentation with operator-supplied weights. No
   clinical weights are bundled, the adapter is 2D slice-based (not a full 3D
   MONAI pipeline), and results are not clinically validated. OHIF interactive
   loading was not automated because it shares Orthanc basic authentication.
9. No full i18n coverage and no browser-driven E2E test yet.
10. Python direct dependencies are pinned exactly; a hash-locked transitive lockfile
    (pip-compile/uv lock) is not yet provided. The frontend uses a committed
    `package-lock.json`.

## Next milestone

1. Add Playwright tests for login → upload → OCR → review → export and the ECG workstation against the Docker stack.
2. Improve table extraction (border detection, merged cells, multi-page tables) with a public dataset.
3. Extend ECG with real licensed image evaluation, phone-photo robustness, rhythm strips, manual lead editing and WFDB export.
4. Phase 4 follow-up: real scanned temperature charts, symbol-based measurement types, rotated/multi-page photo robustness.
5. Phase 5: obtain a licensed clinical model with a defined input/label spec,
   add its adapter and 3D/label-map handling, validate against a public dataset,
   and add an authenticated OHIF reverse proxy.
