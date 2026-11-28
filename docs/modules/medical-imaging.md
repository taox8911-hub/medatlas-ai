# Medical Imaging Module

Path: `modules/medical_imaging/` + backend imaging API.

## Current status: Phase 5 MVP

| Capability | Status |
| --- | --- |
| DICOM metadata parsing | implemented and tested |
| PHI replacement + anonymised storage | implemented and tested (helper, not a validated PS3.15 profile) |
| Integrity checks (required tags, pixel length) | implemented and tested |
| Study/Series/Instance persistence | implemented and tested |
| Authenticated pixel preview | implemented and tested (PNG from real PixelData) |
| Anonymised DICOM download | implemented and tested |
| Orthanc REST client + optional upload/status | partial; mock-tested, server not deployed |
| OHIF viewer | interface only (configurable launch URL, not bundled/verified) |
| MONAI inference | not implemented (no weights, no model-specific adapter) |
| Segmentation visualization | not implemented; API refuses fake masks |

## API

- `POST /api/v1/imaging/dicom` uploads one DICOM, validates it, replaces PHI,
  stores the anonymised object and upserts Study → Series → Instance.
- `GET /api/v1/imaging/studies` and `/studies/{id}` list metadata and series.
- `GET /api/v1/imaging/series/{id}/instances` lists instances.
- `GET /api/v1/imaging/instances/{id}/preview` renders real pixels to PNG.
- `GET /api/v1/imaging/instances/{id}/file` returns the anonymised DICOM.
- `GET /api/v1/imaging/orthanc/status` reports optional Orthanc state.
- `GET/POST /api/v1/imaging/models` registers metadata only.
- `POST /api/v1/imaging/inference` is intentionally blocked until a model weight
  path, torch/MONAI runtime and model-specific adapter are available.

## Data model

`ImagingStudy` (study UID, date, modality, patient hash), `ImagingSeries`
(series UID, number, body part), `ImagingInstance` (SOP UID, dimensions,
photometric interpretation, transfer syntax, storage key, SHA-256, anonymised
flag), and `ImagingInferenceTask` (queued/blocked status and error).

## Anonymisation scope

The helper replaces patient name/ID/birth date, institution, physician,
station/device and accession identifiers. Study/Series/SOP UIDs are retained to
preserve clinical association. This is **not** a validated PS3.15 Basic
Application Level Confidentiality Profile; review before releasing data.

## Orthanc

Set `MEDATLAS_ORTHANC_ENABLED=true`, `MEDATLAS_ORTHANC_URL`,
`MEDATLAS_ORTHANC_USERNAME`, `MEDATLAS_ORTHANC_PASSWORD`. On ingest, the
anonymised instance is uploaded; an outage produces a warning while the local
copy is retained.

## OHIF

Set `MEDATLAS_OHIF_BASE_URL`; study detail then exposes
`.../viewer?StudyInstanceUIDs=<uid>`. A verified OHIF deployment is not bundled.

## MONAI / inference policy

No weights are downloaded automatically. The registry stores model metadata and
an optional weight path. Inference is rejected with an explicit message if
weights/runtime/adapter are missing; no empty masks or random overlays are
returned.

## Tests

- `tests/unit/test_imaging_and_quality.py`
- `backend/tests/test_imaging_api.py`
