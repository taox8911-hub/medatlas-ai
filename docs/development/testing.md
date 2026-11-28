# Testing Strategy

## Principles

- Tests assert business behavior, not just HTTP status codes.
- No fake OCR/ECG results in production code. Tests use synthetic inputs and
  verified real inference.
- CI without GPU runs CPU tests; GPU-only tests are marked and reported as not
  executed when unavailable.
- Synthetic data is generated at test time and never committed as patient data.

## Backend

```bash
python -m pytest -q
```

Layout:

| Path | Coverage |
| --- | --- |
| `backend/tests/test_health_auth.py` | health, login, RBAC, system honesty |
| `backend/tests/test_documents_ocr.py` | upload validation, PDF text layer, real image OCR, task lifecycle, review, export, audit, dashboard |
| `tests/unit/test_document_parser.py` | multi-page PDF/TIFF, text layer, corrupt/unsupported inputs |
| `tests/unit/test_ocr_pipeline.py` | block provenance, digital text path, field candidates, table clustering |
| `tests/unit/test_ecg.py` | calibration, digitisation, filters, R peaks, HR |
| `tests/unit/test_imaging_and_quality.py` | DICOM/integrity, PHI, Orthanc client/outage, quality checks, explicit unimplemented errors |
| `tests/unit/test_text_and_provenance.py` | normalisation, append-only fields |

Markers:

```bash
pytest -m "not ocr"    # skip the slower real OCR test
pytest -m gpu          # GPU-only tests (none implemented yet; reported as such)
```

The real OCR test (`test_image_ocr_runs_real_model`) executes PP-OCRv4 ONNX on a
synthetic image and asserts recognised content, confidence and engine version.

## Frontend

```bash
cd frontend
npm test            # Vitest + Testing Library
npm run typecheck   # tsc strict
npm run lint        # ESLint
npm run build       # production build
```

## Static analysis

```bash
python -m ruff check backend modules tests scripts
python -m ruff format --check backend modules tests scripts
python -m mypy backend/app
```

## Integration/E2E status

- API-level E2E is covered in `backend/tests/test_documents_ocr.py`.
- The Docker CPU/GPU stack was started locally on 2026-11-28; PostgreSQL,
  Redis, MinIO and Celery were exercised, and GPU OCR was verified with
  `CUDAExecutionProvider` on a GTX 1060.
- Automated integration tests for Docker services are not yet checked into CI.
- Browser E2E (Playwright) is planned; manual browser verification was performed
  for login, upload, OCR, revision and approval.
- GPU inference was executed in the Docker GPU worker; the local development
  venv remains CPU-only.

## Fixtures

Fixtures are generated with ReportLab (PDF), Pillow (images), NumPy/SciPy (ECG
signals) and pydicom (DICOM). See `DATASETS.md` for licensing.
