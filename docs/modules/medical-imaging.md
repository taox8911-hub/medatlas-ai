# Medical Imaging Module

Path: `modules/medical_imaging/`

## Current status

| Capability | Status |
| --- | --- |
| DICOM metadata parsing | implemented and tested |
| DICOM PHI replacement | implemented and tested (not PS3.15-validated) |
| Integrity checks (tags, pixel length) | implemented and tested |
| Orthanc REST client | implemented, mock-tested, not deployed |
| DICOM upload/Study API | not implemented |
| OHIF Viewer | not implemented |
| MONAI inference | not implemented, no weights |
| Segmentation overlay | not implemented |

## DICOM handling

`read_dicom(bytes)` returns safe metadata plus the dataset:

- Study/Series/SOP Instance UIDs, modality, study date,
- rows/columns, photometric interpretation, bits allocated, transfer syntax,
- SHA-256-derived patient identifier (first 16 hex chars),
- integrity flags (required tags, file meta, pixel data length).

`anonymize_dataset()` replaces patient/institution/physician identifiers and
clears the birth date. UIDs are retained to preserve study association. **This is
not a validated DICOM de-identification profile**; do not rely on it for release
of identifiable data without a formal review.

## Orthanc client

Methods: `health`, `upload_instance`, `list_studies`, `study`, `list_series`,
`series`, `list_instances`, `instance_file`.

HTTP failures raise `OrthancUnavailableError` (unreachable) or `OrthancError`
(non-2xx). An outage never becomes an empty study list. Configure the base URL,
basic auth and timeout via `OrthancConfig`.

## MONAI contract

`ModelSpec` records name, task, version, framework, weights, license and source.
`run_segmentation()`:

- fails if torch/MONAI are missing,
- fails if no weight path is configured,
- fails if the weight file does not exist,
- currently raises `ModuleNotImplementedError` for the generic sliding-window
  adapter (model-specific adapters pending).

No model is downloaded automatically. `scripts/download_models.py` requires an
explicit model name and license acceptance.

## Planned integration

1. DICOM upload endpoint + MinIO storage + Study/Series/Instance persistence.
2. Orthanc service behind a feature flag; bridge study metadata.
3. OHIF Viewer route linked to patient/encounter.
4. torch-worker with model registry, explicit weights and inference jobs.
5. Segmentation overlays and review; metrics only with validated models.
