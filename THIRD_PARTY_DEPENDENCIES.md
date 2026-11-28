# Third-party dependencies and licenses

This inventory covers direct runtime and development dependencies verified in
this repository. It is **not legal advice**; review licenses with your legal
team before distribution or commercial use.

**Project license:** Apache-2.0 (code only).

## Python runtime

| Package | Version | License | Notes |
| --- | --- | --- | --- |
| fastapi | 0.162.5 | MIT | |
| starlette | 1.7.0 | BSD-3-Clause | transitive |
| uvicorn | 0.54.0 | BSD-3-Clause | |
| pydantic | 2.14.4 | MIT | |
| pydantic-settings | 2.15.0 | MIT | |
| SQLAlchemy | 2.0.58 | MIT | |
| Alembic | 1.20.1 | MIT | |
| psycopg | 3.3.9 | LGPL-3.0 | dynamic linking; ship license text |
| python-multipart | 0.0.32 | Apache-2.0 | |
| PyJWT | 2.15.1 | MIT | |
| bcrypt | 5.0.0 | Apache-2.0 | |
| redis-py | 8.1.0 | MIT | |
| celery | 5.7.0 | BSD-3-Clause | |
| minio-py | 7.2.20 | Apache-2.0 | client only |
| pypdfium2 | 5.15.2 | BSD-3-Clause OR Apache-2.0 | PDF rendering/text; PDFium is BSD-3-Clause |
| rapidocr-onnxruntime | 1.4.4 | Apache-2.0 | PP-OCRv4 ONNX weights bundled |
| onnxruntime | 1.23.2 | MIT | CPU build |
| numpy | 2.2.6 (1.26.4 in torch-worker for MONAI 1.4) | BSD-3-Clause | |
| pillow | 12.3.0 | HPND | Historical Permission Notice and Disclaimer |
| pydicom | 3.0.2 | MIT | |
| scipy | 1.15.3 | BSD-3-Clause | |
| httpx | 0.28.1 | BSD-3-Clause | Orthanc client / scripts |
| opencv-python(-headless) | 5.1.0.95 | Apache-2.0 | pulled by RapidOCR |

## Python development / test

| Package | Version | License |
| --- | --- | --- |
| pytest | 9.2.0 | MIT |
| pytest-cov | 7.1.0 | MIT |
| ruff | 0.17.6 | MIT |
| mypy | 2.4.1 | MIT |
| reportlab | 5.1.0 | BSD-3-Clause |
| httpx2 | 2.14.0 | BSD-3-Clause (test client requirement of Starlette 1.7) |

## Frontend

| Package | Version | License |
| --- | --- | --- |
| react / react-dom | 19.3.1 | MIT |
| react-router-dom | 7.18.7 | MIT |
| @tanstack/react-query | 5.108.4 | MIT |
| zustand | 5.1.0 | MIT |
| axios | 1.21.1 | MIT |
| antd | 6.7.2 | MIT |
| @ant-design/icons | 6.3.4 | MIT |
| echarts | 6.1.0 | Apache-2.0 |
| echarts-for-react | 3.1.0 | MIT |
| konva | 10.11.0 | MIT |
| react-konva | 19.3.2 | MIT |
| dayjs | 1.11.23 | MIT |
| vite | 8.4.0 | MIT |
| typescript | 6.0.3 | Apache-2.0 |
| vitest | 5.1.2 | MIT |
| eslint | 10.15.0 | MIT |
| jsdom | 29.1.1 | MIT |

## Infrastructure images

| Image | License | Notes |
| --- | --- | --- |
| postgres:16-alpine | PostgreSQL License | permissive |
| redis:7.2-alpine | BSD-3-Clause | intentionally pinned to 7.2; newer Redis releases use different licenses |
| minio/minio | **AGPL-3.0** | runs as a separate service; AGPL network-use obligations and redistribution must be reviewed |
| nginx:1.27-alpine | BSD-2-Clause | |
| node:24-alpine | MIT | build stage only |
| nvidia/cuda | NVIDIA Container Toolkit / CUDA EULA | GPU image |
| pytorch/pytorch | BSD-3-Clause | optional torch-worker image |
| orthanc/orthanc | **GPL-3.0** | optional, separate service; profile `dicom` |

## License cautions

1. **MinIO (AGPL-3.0)** and **Orthanc (GPL-3.0)** are separate services rather
   than linked libraries, but distribution and network-use obligations still
   require review. Provide the corresponding source offer where required.
2. **psycopg (LGPL-3.0)** must be used as an unmodified dynamically linked
   library; include its license.
3. Model weights are **not** covered by this project's code license. See
   `MODEL_LICENSES.md`.
4. PyMuPDF (AGPL-3.0) was deliberately **removed** from the runtime stack in
   favor of pypdfium2 to keep the distributed stack Apache-2.0 compatible.
5. Python direct dependencies are pinned exactly; transitive versions are not
   hash-locked yet. Frontend dependencies use the committed `package-lock.json`.
