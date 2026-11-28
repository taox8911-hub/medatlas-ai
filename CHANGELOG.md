# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-11-27

### Added

- Initial Apache-2.0 project structure, documentation and development tooling.
- FastAPI backend with layered architecture (API, services, repositories, models).
- JWT authentication, bcrypt password hashing and four roles
  (admin, researcher, reviewer, viewer).
- Patient and encounter records.
- Document upload with content validation, SHA-256, page rendering and
  text-layer capture.
- Real OCR pipeline using RapidOCR PP-OCRv4 ONNX, with a version-aware engine
  adapter and CPU/GPU capability checks.
- PDF text-layer extraction using pypdfium2 (permissive license).
- Structured OCR blocks with page, bbox, confidence, source region, method,
  engine and algorithm version.
- Conservative table extraction and regex-based medical field candidates, both
  marked as requiring human review.
- Append-only human revisions, approve/reject workflow and audit log.
- JSON/CSV export with integrity checks.
- React + Ant Design workstation: login, dashboard, documents, OCR workspace
  with Konva bbox overlay, review, patients, system status.
- Honest placeholder workstations for ECG, temperature charts and medical
  imaging (no fabricated waveforms or segmentations).
- ECG calibration, digitisation, filtering and R-peak primitives with synthetic
  tests; temperature axis calibration; DICOM parsing/anonymisation helpers and
  Orthanc client.
- Docker CPU/GPU compose topology, worker images, nginx frontend image and
  environment detection scripts.
- Initial Alembic migration, 60 backend tests and 7 frontend tests.

### Added in ECG Phase 3

- End-to-end ECG image pipeline: quality metrics, paper-quad perspective
  detection, colour-grid spacing, explicit/printed calibration, lead-label OCR
  with 3×4 layout fill, per-lead trace extraction, resampling, filtering,
  R-peak/RR/heart-rate measurement and quality scores.
- ECG database model, Alembic migration, Celery/local task dispatch, API
  endpoints and JSON/CSV/NPZ export.
- ECG workstation: upload/select document, calibration form, polling, original
  image vs ECharts waveform, R markers, lead quality table and export.
- Synthetic 12-lead fixture and tests; Docker Celery ECG worker verified
  (12 leads, 75 bpm synthetic, CPU).
- Fixed worker containers to execute their Celery command instead of starting a
  second API server via the shared entrypoint.

### Verified

- The full Docker CPU/GPU stack was built and started on 2026-11-28.
- GPU OCR ran on an NVIDIA GTX 1060 6GB with `CUDAExecutionProvider`; a
  synthetic image produced 8/8 recognised lines and the task audit recorded
  `device=cuda`.
- OCR worker health is reported to the API through a Celery task, including the
  actual ONNX Runtime session providers.

### Known limitations

- Temperature-chart and medical-imaging image pipelines are not implemented.
- ECG is validated on synthetic/clean scans; phone-photo distortion and
  non-standard layouts are not accuracy-validated.
- Table extraction and field extraction are partial.
- GPU and CPU Docker stacks were built and started locally; GitHub Actions image
  builds still need to run on the pushed repository.
