# API Guide (v0.1)

Base URL: `/api/v1` (Swagger UI at `/docs`, OpenAPI JSON at `/openapi.json`).

## Authentication

```bash
curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"<password>"}'
```

Response:

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "expires_in": 28800,
  "user": {"id": "...", "username": "admin", "role": "admin"}
}
```

Send `Authorization: Bearer <jwt>` on all other requests. Tokens are stateless
and expire after `MEDATLAS_ACCESS_TOKEN_EXPIRE_MINUTES`.

## Roles

| Role | Upload/OCR | Review | Users | Read |
| --- | --- | --- | --- | --- |
| admin | ✅ | ✅ | ✅ | ✅ |
| researcher | ✅ | ❌ | ❌ | ✅ |
| reviewer | ❌ | ✅ | ❌ | ✅ |
| viewer | ❌ | ❌ | ❌ | ✅ |

## Endpoints

### Auth

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/auth/login` | JSON credentials → token |
| GET | `/auth/me` | Current user |
| POST | `/auth/logout` | Writes audit log; client discards token |

### Users (admin)

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/users` | List |
| POST | `/users` | Create with role |
| PATCH | `/users/{id}` | Update profile/role/active/password |

### Patients

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/patients` | List |
| POST | `/patients` | Researcher/admin |
| GET | `/patients/{id}` | Detail |
| PATCH | `/patients/{id}` | Researcher/admin |
| GET | `/patients/{id}/encounters` | Encounters |
| POST | `/patients/encounters` | Create encounter |

### Documents

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/documents` | multipart `file`, optional `patient_id`, `encounter_id` |
| GET | `/documents?status=&offset=&limit=` | List |
| GET | `/documents/{id}` | Detail with pages, latest task, review |
| DELETE | `/documents/{id}` | Admin only |
| GET | `/documents/{id}/pages/{n}/image` | PNG preview (authenticated) |
| GET | `/documents/{id}/file` | Original file (authenticated) |
| POST | `/documents/{id}/ocr` | `{"engine":"auto","min_text_chars":20}` |
| GET | `/documents/{id}/export?format=json|csv` | Export with revisions |

### Tasks / results

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/tasks?status=&document_id=` | List tasks |
| GET | `/tasks/{id}` | Task + page results |
| GET | `/tasks/{id}/results` | Results only |
| GET | `/tasks/results/{result_id}` | Single page result |
| POST | `/tasks/{id}/cancel` | Queued tasks only |

OCR result block shape:

```json
{
  "block_id": "uuid",
  "type": "text",
  "text": "Patient Name: Alice",
  "normalized_text": "Patient Name: Alice",
  "bbox": [72.0, 92.0, 200.0, 108.0],
  "confidence": 1.0,
  "source": {
    "page_number": 1,
    "region_id": "p1-r0001",
    "extraction_method": "pdf_text_layer"
  },
  "metadata": {}
}
```

### Reviews

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/reviews?status=` | List with document + revisions |
| GET | `/reviews/{id}` | Detail |
| POST | `/reviews/{id}/revisions` | Reviewer/admin; append-only |
| POST | `/reviews/{id}/approve` | Reviewer/admin; note optional |
| POST | `/reviews/{id}/reject` | Reviewer/admin; note optional |

Revision request:

```json
{
  "result_id": "...",
  "page_number": 1,
  "block_id": "...",
  "field_path": "text",
  "original_value": "Patient Name: Alice",
  "revised_value": "Patient Name: Alice Chen",
  "reason": "Surname missing in OCR"
}
```

### ECG

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/documents/{id}/ecg` | Queue ECG digitisation for a page |
| GET | `/documents/{id}/ecg` | ECG records for the document |
| GET | `/ecg?status=` | All ECG records |
| GET | `/ecg/{record_id}` | Full report with leads and samples |
| GET | `/ecg/{record_id}/export?format=json|csv|npz` | Export with calibration/provenance |

Request:

```json
{
  "page_number": 1,
  "paper_speed_mm_s": 25,
  "gain_mm_mv": 10,
  "small_grid_px": null,
  "allow_uncorrected": true
}
```

Paper speed and gain must be confirmed by the user or parsed from printed
metadata; the worker fails with an explicit message instead of guessing. The
report includes per-lead `samples` (mV, resampled), `raw_samples`, sampling rate,
source bbox, quality, calibration, R peaks, RR intervals, heart rate and
algorithm version.

### Temperature charts

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/documents/{id}/temperature` | Queue chart digitisation for a page |
| GET | `/documents/{id}/temperature` | Records for a document |
| GET | `/temperature/{id}` | Report + corrections |
| POST | `/temperature/{id}/corrections` | Append-only point correction (reviewer/admin) |
| GET | `/temperature/{id}/corrections` | Correction history |
| POST | `/temperature/merge` | Merge ≥2 successful records from one document |
| GET | `/temperature/{id}/export?format=json|csv` | Export with corrections and provenance |

The request configures the chart axis ranges (`temperature_min_c` /
`temperature_max_c`, pulse, respiration, pain). The pipeline detects the grid and
legend, reads the measurement type from the legend (`unknown` when unclear), and
extracts curves at each time column. Missing printed timestamps are only inferred
from a consistent grid interval and are flagged `timestamp_inferred=true`.

### Medical imaging

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/imaging/dicom` | Upload one DICOM; anonymise, validate, store |
| GET | `/imaging/studies` | Study list |
| GET | `/imaging/studies/{id}` | Study + series + optional OHIF URL |
| GET | `/imaging/series/{id}/instances` | Instance list |
| GET | `/imaging/instances/{id}/preview` | PNG pixel preview |
| GET | `/imaging/instances/{id}/file` | Anonymised DICOM download |
| GET | `/imaging/orthanc/status` | Optional Orthanc health/configuration |
| GET/POST | `/imaging/models` | Model registry metadata (no automatic weights) |
| GET | `/imaging/models/{id}/runtime` | torch/MONAI/weights availability |
| POST/GET | `/imaging/inference` | Queue/list TorchScript inference tasks (weights required) |
| GET | `/imaging/inference/{id}` | Task status, result metadata, error |
| GET | `/imaging/inference/{id}/overlay` | PNG overlay of the middle slice |
| GET | `/imaging/inference/{id}/mask` | NPZ mask stack download |

DICOM ingestion removes patient/institution identifiers before storage and
returns only a truncated patient hash. Image previews are rendered from real
pixel data. No segmentation mask is produced without a registered weight file
and model-specific adapter.

### Dashboard / system

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/dashboard/stats` | Document/task/review counts, GPU, services |
| GET | `/system/info` | Versions, GPU, OCR health, feature statuses |
| GET | `/system/features` | Honest feature status list |
| GET | `/system/gpu` | GPU/provider detection |
| GET | `/system/audit-logs` | Admin, latest 500 |

Public health checks: `GET /health`, `GET /health/ready`.

## Error behavior

- `401` invalid/missing token; `403` role denied; `404` missing resource.
- `409` duplicate username/patient code, active OCR task, already-decided review.
- `422` validation failure, invalid file content, unsupported file type.
- `413` upload too large.
- `503` task dispatch failure (e.g. Celery/Redis unavailable).
- OCR failures are persisted on the task with `status=failed` and an explicit
  `error_message`; the API never reports success without results.

Example error:

```json
{"detail": "An OCR task (abc) is already queued or running for this document."}
```

## Example flow

```bash
TOKEN=$(curl -s -X POST localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"..."}' | jq -r .access_token)

DOC=$(curl -s -X POST localhost:8000/api/v1/documents \
  -H "Authorization: Bearer $TOKEN" \
  -F file=@synthetic_report.pdf | jq -r .id)

TASK=$(curl -s -X POST localhost:8000/api/v1/documents/$DOC/ocr \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"engine":"auto"}' | jq -r .id)

curl -s localhost:8000/api/v1/tasks/$TASK -H "Authorization: Bearer $TOKEN" | jq '.status,.results[0].raw_text'
curl -s "localhost:8000/api/v1/documents/$DOC/export?format=json" \
  -H "Authorization: Bearer $TOKEN" -o export.json
```
