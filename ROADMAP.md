# Roadmap

The roadmap prioritises verified end-to-end behavior over directory breadth.
Every phase ends with tests and a `PROJECT_STATUS.md` update.

## v0.1 — Foundation + OCR closed loop (current)

- [x] Phase 0: repository, licensing, architecture, environment docs
- [x] Phase 1: FastAPI + React + database + auth + upload + queue abstraction + dashboard
- [x] Phase 2 baseline: real OCR, PDF text layer, multi-page, blocks, review, export
- [x] Phase 3–4: real ECG digitisation and temperature/vital-sign chart pipelines
- [x] Phase 5: DICOM ingest, Orthanc/DICOMweb/OHIF, TorchScript 2D inference
- [x] Docker CPU/GPU stack built and verified end-to-end

## v0.2 — Deployment hardening

- Run CPU Compose with PostgreSQL, Redis, MinIO and Celery; fix integration defects.
- Verify GPU OCR image with `onnxruntime-gpu` on a CUDA host.
- Add Playwright E2E: login → upload → OCR → workspace → revision → export.
- Add MinIO integration tests and Celery task tests with a Redis test fixture.
- Add rate limiting / login throttling and refresh-token or session policy.
- Improve audit log filtering and export audit reports.

## v0.3 — Document intelligence quality

- Table structure model or a licensed open Table Transformer adapter with
  border/merged-cell/cross-page support.
- Structured lab report extraction with units, ranges and candidate review.
- Medical NER evaluation on a public, licensed dataset; no clinical claims.
- Layout/reading-order improvements and multi-column support.
- Add document search (text + metadata).

## v0.4 — ECG digitisation MVP

- [x] Image quality assessment and paper-corner detection (simple quadrilateral; explicit warning/failure)
- [x] Grid detection and calibration with confidence; explicit/printed speed/gain
- [x] 12-lead label OCR + standard 3×4 layout inference with inferred-label flags
- [x] Trace extraction, gap handling, coverage/quality metrics, pixel → time/mV
- [x] Resampling, filtering, R peaks, RR and heart rate (synthetic validation)
- [x] ECG workstation with original-image/waveform comparison and R markers
- [x] JSON/CSV/NPZ export with calibration and provenance
- [ ] Real phone-photo evaluation and calibration/waveform error reporting
- [ ] Non-standard layouts, rhythm strips and manual lead-region editing
- [ ] WFDB export after standards compliance

## v0.5 — Temperature charts

- [x] Chart layout, grid and axis-range detection (structured colour charts)
- [x] Legend/swatch OCR and text-based measurement-type recognition (`unknown` when unclear)
- [x] Temperature, pulse, respiration and pain point extraction
- [x] Blood-pressure text extraction and date/time association (inferred timestamps flagged)
- [x] Append-only manual corrections API/UI
- [x] Same-document cross-page merge by timestamp with conflict warnings
- [ ] Real scanned/rotated chart evaluation and symbol-only legend recognition
- [ ] Cross-week/cross-document merge policy and point dragging on the image

## v0.6 — Medical imaging

- [x] DICOM upload and Study/Series/Instance persistence with access control
- [x] Anonymised storage, integrity checks and authenticated preview/download
- [x] Orthanc + DICOMweb deployment, anonymised upload and OHIF launch URL
- [x] Model registry metadata and runtime/weight inspection
- [x] Verified Orthanc + DICOMweb deployment (OHIF via Orthanc plugin)
- [ ] MONAI model-specific adapter, explicit weight management and torch-worker inference
- [ ] Segmentation overlay and review, only after real weights are validated

## v1.0 — Release readiness

- Full test pyramid including browser E2E and GPU-tagged CI jobs.
- Security review, dependency audit and PHI handling review.
- Reproducible Docker images and upgrade/migration guide.
- Complete API/architecture/deployment documentation.
- Published feature status with evidence and explicit non-goals.
