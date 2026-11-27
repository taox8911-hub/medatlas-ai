# Integration tests

Not yet implemented. Planned:

- PostgreSQL + Alembic upgrade/downgrade;
- Redis + Celery OCR task execution;
- MinIO upload/read/delete;
- Orthanc/OHIF behind a Compose profile;
- GPU OCR marked with `@pytest.mark.gpu`.

Until these exist, Docker/PostgreSQL/Redis/MinIO integrations are reported as
`implemented_untested` in `PROJECT_STATUS.md`.
