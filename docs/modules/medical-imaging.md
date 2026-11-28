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
| Orthanc + DICOMweb | implemented and locally verified |
| OHIF viewer | partial: served by Orthanc OHIF plugin; DICOMweb and launch URL verified, interactive load not automated (shared basic auth) |
| TorchScript 2D segmentation inference | implemented and tested locally and in Docker (CPU + CUDA) with a synthetic TorchScript module |
| Real clinical model weights | not bundled: operator must supply weights, adapter metadata and license |
| Segmentation overlay + NPZ mask | implemented and tested (real model output; synthetic test model only) |

## API

- `POST /api/v1/imaging/dicom` uploads one DICOM, validates it, replaces PHI,
  stores the anonymised object and upserts Study → Series → Instance.
- `GET /api/v1/imaging/studies` and `/studies/{id}` list metadata and series.
- `GET /api/v1/imaging/series/{id}/instances` lists instances.
- `GET /api/v1/imaging/instances/{id}/preview` renders real pixels to PNG.
- `GET /api/v1/imaging/instances/{id}/file` returns the anonymised DICOM.
- `GET /api/v1/imaging/orthanc/status` reports optional Orthanc state.
- `GET/POST /api/v1/imaging/models` registers metadata only.
- `POST /api/v1/imaging/inference` queues a TorchScript inference task when the
  model declares `metadata.adapter = "torchscript_2d"` and its weight file
  exists. Tasks run in the local thread dispatcher or the Celery `imaging`
  worker, never in the API request.
- `GET /api/v1/imaging/inference` lists tasks; `GET /inference/{id}` returns
  status/result metadata.
- `GET /api/v1/imaging/inference/{id}/overlay` returns a PNG overlay of the
  middle slice; `/mask` returns the full NPZ mask stack.

## Data model

`ImagingStudy` (study UID, date, modality, patient hash), `ImagingSeries`
(series UID, number, body part), `ImagingInstance` (SOP UID, dimensions,
photometric interpretation, transfer syntax, storage key, SHA-256, anonymised
flag), and `ImagingInferenceTask` (status, options, result metadata, stored
overlay/mask keys and error).

## Anonymisation scope

The helper replaces patient name/ID/birth date, institution, physician,
station/device and accession identifiers. Study/Series/SOP UIDs are retained to
preserve clinical association. This is **not** a validated PS3.15 Basic
Application Level Confidentiality Profile; review before releasing data.

## Orthanc

Compose starts `jodogne/orthanc-plugins` (Orthanc 1.13 + DICOMweb + OHIF) and
the API uses `MEDATLAS_ORTHANC_ENABLED=true`,
`MEDATLAS_ORTHANC_URL=http://orthanc:8042`,
`MEDATLAS_ORTHANC_USERNAME=orthanc`, `MEDATLAS_ORTHANC_PASSWORD=orthanc` by
default. On ingest, the anonymised instance is uploaded; an outage produces a
warning while the local copy is retained. Change the default local credentials
before exposing port 8042.

## OHIF

Set `MEDATLAS_OHIF_BASE_URL` (default `http://localhost:8042/ohif`); study detail
then exposes `.../viewer?StudyInstanceUIDs=<uid>`. The viewer is served by the
Orthanc OHIF plugin and shares Orthanc basic authentication.

## Inference policy and the TorchScript adapter

No weights are downloaded automatically. The registry stores model metadata and
an optional weight path. Inference is rejected with an explicit message if
weights, a supported adapter, or the runtime are missing; no empty masks or
random overlays are returned. The path must be absolute and readable by both the
API (which validates it) and the worker; in Docker use
`/app/models/weights/<file>` (host `models/weights/` is mounted read-only).

The implemented adapter is `torchscript_2d`:

- the weight file must be a TorchScript module accepting `[1, 1, H, W]`
  (`[B, 1, H, W]` when batching) and returning a single-channel
  logit/probability map;
- `metadata.input_size` controls resizing (default `[256, 256]`);
- per-plane intensity normalization uses the 1st/99th percentiles;
- `threshold`, `apply_sigmoid`, `batch_size` and `empty_cache` can be set at
  registration, per task, or globally with `MEDATLAS_GPU_BATCH_SIZE` /
  `MEDATLAS_GPU_EMPTY_CACHE` (defaults `1` / `true`, sized for a 6 GB card);
- with `empty_cache` enabled, `torch.cuda.empty_cache()` runs after each batch so
  a long series does not keep growing the reserved CUDA pool;
- the default series limit is 256 slices.

The test suite traces a tiny convolutional module and runs the full API pipeline.
That module is a **test fixture**, not a clinical model. The repository contains
no diagnostic weights, and no output is a validated medical device result.

## Tests

- `tests/unit/test_imaging_and_quality.py` (includes multi-channel output rejection)
- `backend/tests/test_imaging_api.py` (TorchScript API pipeline)
