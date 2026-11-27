# Project Status

**Version:** 0.1.0
**Updated:** 2026-11-27
**Milestone:** Phase 0 + Phase 1 + Phase 2 OCR closed loop; Phase 3鈥? contracts only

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
| Task dispatch abstraction | `implemented_tested` | Local thread dispatcher tested; Celery dispatcher implemented, Redis not available locally |
| Dashboard statistics | `implemented_tested` | Real SQL aggregates + live GPU/service probes |
| GPU / provider detection | `implemented_tested` | `nvidia-smi` + onnxruntime + torch probes; no capability inflation |
| Docker CPU/GPU stack | `implemented_untested` | Files provided; Docker daemon was not running, images not built here; compose config validated |
| CI workflows | `implemented_untested` | Workflow files provided; not executed (repository not pushed) |

## OCR and document intelligence

| Capability | Status | Evidence / limitation |
| --- | --- | --- |
| Image OCR (PNG/JPEG/TIFF/BMP) | `implemented_tested` | `test_image_ocr_runs_real_model` runs PP-OCRv4 ONNX on a synthetic image (`@pytest.mark.ocr`) |
| PDF text-layer extraction | `implemented_tested` | PDFium char boxes 鈫?lines 鈫?bbox; digital pages skip OCR |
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
| Pixel trace 鈫?time/mV | `implemented_tested` | Column median mask, interpolation, coverage guard |
| Filtering / baseline / quality | `implemented_tested` | Zero-phase band-pass, 50 Hz notch, median baseline, quality score |
| R peak / RR / HR | `implemented_tested` | Synthetic 75 bpm signal, target within 4 bpm; no real ECG accuracy claim |
| Image quality assessment / perspective correction | `not_implemented` | Planned |
| Grid detection & auto calibration | `not_implemented` | Planned |
| 12-lead segmentation / lead labels | `not_implemented` | Must return unknown when unavailable; not built |
| Waveform extraction & artifact handling | `not_implemented` | Planned |
| ECG workstation / export formats | `interface_only` | Data contract only; no waveform rendering or WFDB/NPZ export |

## Temperature / vital-sign charts

| Capability | Status |
| --- | --- |
| Axis calibration helper | `implemented_tested` |
| Data contract with `measurement_type=unknown` | `interface_only` |
| Layout/grid detection, legend, curves, cross-page merge | `not_implemented` |

## Medical imaging

| Capability | Status | Evidence / limitation |
| --- | --- | --- |
| DICOM metadata parsing | `implemented_tested` | Synthetic CT dataset; integrity and required tags |
| DICOM PHI replacement | `implemented_tested` | Replaces patient/institution tags; **not** validated against PS3.15 full profile |
| DICOM upload API / Study-Series-Instance persistence | `not_implemented` | Planned Phase 5 |
| Orthanc REST client | `partial` | Health/upload/query methods; mock-tested; not deployed |
| OHIF Viewer | `not_implemented` | 鈥?|
| MONAI inference | `not_implemented` | Adapter contract only; no torch/MONAI in verified env, no weights |
| Segmentation visualization | `not_implemented` | 鈥?|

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
| ECG / temperature / imaging pages | `interface_only` | Honest unavailable states, no fake waveforms or images |
| i18n | `partial` | Chinese-first; shell/common strings have EN dictionary; pages not fully translated |
| E2E browser automation (Playwright) | `not_implemented` | Manual browser verification only; automated browser CI pending |

## Verified environment

| Item | Value |
| --- | --- |
| OS | Windows (win32), Python 3.10.11 |
| CPU | local workstation (see `scripts/check_environment.py`) |
| GPU | NVIDIA GeForce GTX 1060 6GB |
| NVIDIA driver | 581.57 |
| Driver-reported CUDA | 13.0 |
| onnxruntime | 1.23.2, providers: `AzureExecutionProvider`, `CPUExecutionProvider` |
| OCR inference device | **CPU** (onnxruntime-gpu not installed in this environment) |
| PyTorch | Not installed (expected only in optional torch-worker) |
| Docker | CLI 29.1.2 / Compose 2.40.3, daemon **not running** during build |

> A detected GPU does not mean GPU inference. GPU OCR requires
> `onnxruntime-gpu` and a matching CUDA runtime in the OCR worker image.

## Test results (2026-11-27)

```text
python -m pytest -q
54 passed

cd frontend
npm test          -> 7 passed (2 files)
npm run typecheck -> passed
npm run lint      -> passed
npm run build     -> passed (dist generated)
ruff check        -> passed
ruff format --check -> passed
mypy backend/app  -> passed (54 files)
docker compose config -> valid (CPU and GPU override combinations)
scripts/smoke_test.py -> all checks passed against a live API
```

Browser verification (manual, in-app Chromium): login as admin 鈫?dashboard 鈫?upload synthetic PDF with auto-OCR 鈫?workspace with page image and bbox overlay 鈫?candidate fields 鈫?select block 鈫?append revision 鈫?approve review. No console
errors. No screenshots are published; no synthetic results were used.

Docker image builds, real PostgreSQL/Redis/MinIO integration and browser
automation (Playwright) were **not** executed in this environment and are not
claimed as verified.

## Known limitations

1. No GPU inference was executed; the local OCR path is CPU.
2. Local development uses SQLite and a thread dispatcher; production compose uses PostgreSQL/Redis/Celery.
3. Table extraction is heuristic and conservative; it can produce partial grids and must not be treated as complete table understanding.
4. Medical field extraction is regex-based and not a clinical NLP model.
5. PDF pages with non-zero rotation skip the text layer and fall back to OCR.
6. MinIO backend, Celery workers and Docker images are implemented but not integration-tested here.
7. DICOM de-identification is a helper, not a validated PS3.15 profile.
8. No ECG/temperature/imaging image pipeline, no model weights.
9. No full i18n coverage and no browser-driven E2E test yet.
10. Python direct dependencies are pinned exactly; a hash-locked transitive lockfile
    (pip-compile/uv lock) is not yet provided. The frontend uses a committed
    `package-lock.json`.

## Next milestone

1. Run Docker CPU stack end-to-end with PostgreSQL/Redis/MinIO/Celery and fix integration defects.
2. Add Playwright tests for login 鈫?upload 鈫?OCR 鈫?review 鈫?export.
3. Improve table extraction (border detection, merged cells, multi-page tables) with a public dataset.
4. Implement ECG image pipeline incrementally: quality/perspective 鈫?grid calibration 鈫?lead segmentation 鈫?trace extraction, with licensed test data.
5. Add DICOM upload/Study API and Orthanc integration behind a feature flag; integrate OHIF.
