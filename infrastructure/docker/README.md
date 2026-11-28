# Docker assets

| File | Purpose |
| --- | --- |
| `Dockerfile.frontend` | multi-stage Vite build + nginx runtime |
| `Dockerfile.ocr-worker-gpu` | CUDA 12.4 + onnxruntime-gpu OCR worker |
| `Dockerfile.torch-worker` | optional PyTorch worker for TorchScript imaging inference (no weights bundled) |
| `nginx.conf` | SPA fallback + `/api` and `/health` reverse proxy |

The API/CPU worker image is `backend/Dockerfile` (build context: repository root).

Build examples:

```bash
docker build -f backend/Dockerfile -t medatlas-api:0.1.0 .
docker build -f infrastructure/docker/Dockerfile.frontend -t medatlas-frontend:0.1.0 .
```

No image was built in the environment where this release was prepared (Docker
daemon was not running); treat image builds as unverified until CI produces them.
