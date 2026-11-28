# Architecture Overview

## Goals

- A runnable platform before breadth: real upload → OCR → review → export.
- Clear module boundaries so AI dependencies stay out of the API process.
- Every structured result traceable to source page/region/model/algorithm.
- CPU-only development, optional GPU acceleration without capability inflation.

## Layers

```
backend/app/
  api/            HTTP routers, request/response schemas, dependencies
  services/       application use cases (documents, OCR orchestration, review, dashboard)
  repositories/   SQLAlchemy queries (no business rules)
  models/         domain persistence models
  security/       JWT, password hashing, role dependencies
  storage/        local / MinIO object storage abstraction
  workers/        Celery app and queue entry points
modules/          reusable analysis code (OCR, ECG, charts, imaging, quality)
frontend/         React workstation
```

Rules:

1. Routers do not run inference or compose SQL directly.
2. Services may use repositories and modules; modules do not import the backend.
3. Repositories only read/write database rows.
4. All file paths go through `app.storage`; user filenames never become paths.

## Runtime topology

- **Local development:** SQLite + local filesystem + `LocalDispatcher`
  (thread pool) + Uvicorn. No Redis/MinIO needed.
- **Docker deployment:** PostgreSQL + Redis + Celery + MinIO + nginx; API and
  workers are separate containers. AI workers have independent images.

## OCR data flow

```text
upload
  → validate extension + magic bytes + size
  → pypdfium2 / PIL render pages to PNG, extract PDF text layer
  → Document + DocumentPage rows (text_layer stored as JSON)
  → store original + page images
OCR task
  → TaskDispatcher (local thread or Celery queue)
  → per page: digital text layer (if enough chars) or RapidOCR
  → blocks with normalized text, bbox, confidence, source, method
  → layout table grouping + regex field candidates (marked review_required)
  → OCRResult rows, document completed, ReviewTask created
review
  → append-only FieldRevision rows (original preserved)
  → approve/reject with audit log
export
  → JSON/CSV; apply reviewed_text overlay; integrity check; audit
```

## Persistence model

| Entity | Purpose |
| --- | --- |
| User | account, bcrypt hash, role |
| Patient / Encounter | pseudonymous linkage |
| Document / DocumentPage | original file, hash, page images, text layer |
| OCRTask / OCRResult | task lifecycle and page-level block JSON |
| ReviewTask / FieldRevision | review state and append-only human edits |
| AuditLog | security-relevant actions |
| ModelRegistry | model metadata, license and status (no weights) |

## Provenance

Each block stores:

```json
{
  "block_id": "uuid",
  "type": "text",
  "text": "raw text",
  "normalized_text": "normalized text",
  "bbox": [x0, y0, x1, y1],
  "confidence": 0.98,
  "source": {
    "page_number": 1,
    "region_id": "p1-r0001",
    "extraction_method": "ocr:rapidocr"
  },
  "metadata": {}
}
```

Page results add engine, engine version, algorithm version, processing time,
warnings and page dimensions. Revisions reference `result_id` + `block_id` and
never mutate the block.

## Security boundaries

- API authentication: JWT bearer token; role checks on every write.
- Upload validation: extension allowlist, magic/content validation, 50 MB cap,
  pixel-count guard, SHA-256.
- PHI: basic log redaction and DICOM replacement helpers, not a full
  de-identification guarantee.
- Secrets: environment only; production rejects the development secret and debug.
- Export and review decisions are audited.

## Scaling notes

- OCR is CPU/GPU heavy; run Celery workers horizontally with queue routing.
- API upload rendering is synchronous; very large PDFs should move page
  rendering to a worker in a future version.
- Block JSON keeps page results self-contained; this favors traceability over
  normalized relational queries. Add a derived search index if needed.

## Non-goals for v0.1

Clinical diagnosis, full PS3.15 de-identification and multicast DICOM are not
implemented. OHIF is served by Orthanc but interactive loading is not automated.
