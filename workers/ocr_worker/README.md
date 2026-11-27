# OCR worker

This directory documents the OCR worker. The worker is **not** a separate code
base: it runs the Celery application in
`backend/app/workers/celery_app.py` with the `ocr` queue and executes
`app.services.ocr_service.execute_ocr_task`.

## Run locally (requires Redis and Celery dispatcher)

```bash
cd backend
celery -A app.workers.celery_app worker --loglevel=INFO --queues=ocr --concurrency=2
```

## Environment separation

- OCR uses `rapidocr-onnxruntime` (PP-OCRv4 ONNX, bundled weights).
- The default Docker image is CPU-only.
- GPU OCR uses `infrastructure/docker/Dockerfile.ocr-worker-gpu`, which installs
  `onnxruntime-gpu==1.23.2` on a CUDA 12.4 / cuDNN 9 runtime.
- PaddleOCR, PyTorch and MONAI are intentionally **not** installed in this
  worker.
