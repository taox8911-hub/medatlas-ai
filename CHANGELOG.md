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
- Initial Alembic migration, 72 backend tests and 7 frontend tests.

### Added in Phase 4.1 (real hospital vital-sign layout)

- Dedicated adapter for the 7-day × 6 four-hour Chinese hospital chart layout:
  bottom symbol legend, three left axes (respiration/pulse/temperature), pain
  row, red day separators and blood-pressure table.
- Time-grid selection, date/time reconstruction from the printed admission date
  and 03/07/11/15/19/23 pattern, per-series axis calibration and y-range
  colour extraction.
- Marker-template temperature-type inference with an explicit manual override
  (`measurement_type_override`) when the legend symbols are ambiguous.
- Synthetic hospital-layout fixture and adapter regression tests.

### Added in Temperature Phase 4

- Temperature/vital-sign chart pipeline: grid detection, legend/swatch OCR,
  measurement-type recognition with `unknown` fallback, axis calibration,
  temperature/pulse/respiration/pain curves, blood-pressure text, date mapping
  with inferred-time flags, and per-series quality.
- Temperature database models and migration, chart Celery worker, API endpoints,
  JSON/CSV export, append-only corrections and same-document cross-page merge.
- Temperature workstation: document upload/selection, recognition polling,
  original image, per-series ECharts view, correction modal, blood-pressure table,
  history and merge controls.
- Synthetic chart fixture and unit/API tests; Docker `chart-worker` completed
  a real chart task in ~3.1 s and corrections/export were verified through the
  Docker API.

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

### Added in Phase 5 (medical imaging MVP)

- DICOM ingestion with integrity validation, PHI replacement, SHA-256, anonymised
  storage and Study/Series/Instance persistence.
- Authenticated pixel preview, DICOM download, study/series/instance APIs and audit.
- Orthanc 1.13 with DICOMweb and OHIF deployed in Compose; anonymised upload,
  status and remote study query verified; study launch URLs generated.
- MONAI model registry/runtime inspection and inference rejection when weights or
  a model-specific adapter are unavailable.
- Imaging model registry, runtime/weights inspection and blocked inference requests;
  no fake segmentation is produced without weights and an adapter.
- Imaging workstation for DICOM upload, study/series/instance browsing, preview and
  model registry.

### Added in Phase 5 follow-up (TorchScript segmentation)

- Model-driven 2D slice inference adapter (`torchscript_2d`): operator-supplied
  TorchScript weights, percentile normalization, configurable input size,
  threshold/sigmoid, CUDA/CPU selection and a 256-slice guard.
- Async execution through the local dispatcher or Celery `imaging` queue; result
  metadata, stored overlay PNG and full NPZ mask stack; API endpoints for task
  result, overlay and mask download.
- Imaging workstation task list with polling, overlay preview and mask download;
  model registration form for adapter/input-size/threshold metadata.
- Conservative refactor so the torch worker only imports DB/storage/inference
  modules (no FastAPI or OCR dependencies); `opencv-python-headless` added to the
  optional torch-worker image.
- Batched TorchScript inference (`MEDATLAS_GPU_BATCH_SIZE`, default 1) with
  optional CUDA cache release (`MEDATLAS_GPU_EMPTY_CACHE`), tested against a
  single-slice baseline.
- Torch worker health task (`medatlas.torch.health`) so system status reports the
  actual imaging runtime instead of the API's CPU-only torch state.
- End-to-end test with a synthetic traced module: queue → succeed → overlay →
  mask. This is a test fixture, not a clinical model.
- Docker `torch` profile verified end-to-end with Celery, PostgreSQL and MinIO:
  CPU and CUDA tasks succeeded (`device=cuda` on a GTX 1060), overlay PNG and NPZ
  mask served through the API.

### Known limitations

- Temperature charts and ECG are validated on synthetic/structured images; real
  scans and phone photos are not accuracy-validated.
- No clinical imaging weights are bundled. The implemented adapter is
  TorchScript 2D and has not been validated on a public clinical dataset.
- Table extraction and field extraction are partial.
- GPU and CPU Docker stacks were built and started locally; GitHub Actions image
  builds still need to run on the pushed repository.
