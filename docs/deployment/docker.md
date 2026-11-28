# Docker Deployment

## Prerequisites

- Docker Engine / Docker Desktop with Compose v2
- 5+ GB free disk (OCR dependencies and images)
- For GPU: NVIDIA driver + NVIDIA Container Toolkit; CUDA 12.x compatible host

## Configure

```bash
cp .env.example .env
```

Set at minimum:

```dotenv
MEDATLAS_SECRET_KEY=<random 48+ chars>
POSTGRES_PASSWORD=<strong password>
MINIO_ROOT_USER=medatlas
MINIO_ROOT_PASSWORD=<strong password>
MEDATLAS_BOOTSTRAP_ADMIN_PASSWORD=<strong initial admin password>
MEDATLAS_BOOTSTRAP_ADMIN_USERNAME=admin
```

Compose overrides local development settings with PostgreSQL, Redis, MinIO and
the Celery dispatcher. The API container applies `alembic upgrade head` on start.

## CPU stack

```bash
docker compose -f docker-compose.yml -f docker-compose.cpu.yml up -d --build
```

Services: `postgres`, `redis`, `minio`, `api`, `ocr-worker`, `ecg-worker`,
`chart-worker`, `frontend`. The ECG worker implements the Phase 3 digitisation
pipeline; the chart worker is wired but temperature-chart recognition is not
implemented and no task is produced by the API.

Orthanc is part of the default stack (`jodogne/orthanc-plugins`, DICOMweb + OHIF):

- HTTP: http://localhost:8042 (local default credentials `orthanc/orthanc`)
- DICOM: port 4242
- OHIF: http://localhost:8042/ohif
- API uploads anonymised instances automatically when `MEDATLAS_ORTHANC_ENABLED=true`.

Change the default Orthanc credentials before exposing it outside localhost.

## GPU stack

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
```

- `ocr-worker` is rebuilt from `infrastructure/docker/Dockerfile.ocr-worker-gpu`
  (CUDA 12.4 runtime, onnxruntime-gpu 1.23.2).
- `torch-worker` has a GPU reservation but is only started with
  `--profile torch`; it has no weights and no implemented inference.
- Verify the actual OCR device:

```bash
python scripts/check_gpu.py
curl -s localhost:8000/api/v1/system/gpu -H "Authorization: Bearer $TOKEN" | jq .ocr_engine_device
```

A host GPU being visible is not proof of GPU inference.

## Ports

| Service | Port |
| --- | --- |
| frontend (nginx) | 5173 → 80 |
| API | 8000 |
| MinIO API / Console | 9000 / 9001 |
| Orthanc (profile) | 8042 / 4242 |

## Operations

```bash
docker compose ps
docker compose logs -f api
docker compose exec api python -c "import app; print(app.__version__)"
docker compose exec api alembic current
docker compose down          # keep volumes
docker compose down -v       # DESTROYS postgres/minio/redis data
```

Backups:

- PostgreSQL: `pg_dump -U medatlas medatlas`
- MinIO: mirror the `medatlas` bucket with `mc`
- Keep `.env` secrets outside backups or encrypt them.

## Verification status

- CPU and GPU Compose stacks were built and started locally on 2026-11-28.
- PostgreSQL, Redis, MinIO, Celery and the frontend were exercised together.
- GPU OCR was verified on a GTX 1060 6GB: ONNX Runtime session providers
  `CUDAExecutionProvider`, 8/8 OCR lines, audit record `device=cuda`.
- GitHub Actions image builds are still pending on the pushed repository.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| API exits with secret error | `MEDATLAS_SECRET_KEY` too short or default in production |
| API unhealthy | `docker compose logs api`; database migrations; MinIO credentials |
| OCR task stays queued | `docker compose logs ocr-worker`; Redis reachability |
| GPU requested but fails | `onnxruntime-gpu` installed? CUDA/cuDNN libs present? driver compatible? |
| Upload 413 | `MEDATLAS_MAX_UPLOAD_MB` and nginx `client_max_body_size` |
| Login fails after restart | Bootstrap admin only runs when the users table is empty |
