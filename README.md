# MedAtlas AI

**Medical Document Intelligence & Imaging Platform**
**医疗文档智能识别与医学影像分析平台**

MedAtlas AI 是一个模块化、可独立部署、支持 NVIDIA GPU 加速的医疗 AI 开源平台。当前版本提供**可实际运行、登录、上传文档、执行真实 OCR、逐页查看识别结果、人工复核与导出的端到端闭环**，同时为 ECG 数字化、体温单识别和医学影像建立了明确的数据契约与开发计划。

> **重要声明**：本项目是研究与工程平台，**不是临床诊断系统或医疗器械**。所有 AI 输出均为辅助结果，必须由具备资质的专业人员复核。在完成相应验证、合规与监管许可之前，不得用于临床决策。

---

## 1. 项目介绍

医疗文档往往以扫描件、图片型 PDF、文本型 PDF 和复杂表格的形式存在，识别结果又必须可追溯、可复核、可导出。MedAtlas AI 针对这一流程提供：

- 真实 OCR 推理（RapidOCR / PP-OCRv4 ONNX），不是固定 JSON 或模拟结果；
- 文本型 PDF 直接提取数字文本层，保留逐行坐标；
- 统一的结构化 Block 模型：原文、标准化文本、页码、坐标、置信度、来源区域、提取方法；
- 每页原图预览与识别框叠加；
- 人工修订追加记录，原始 OCR 结果永不被覆盖；
- JSON / CSV 导出，包含引擎版本、坐标、置信度和修订历史；
- GPU / CPU 能力检测：检测到 GPU 不等于 GPU 推理，实际设备如实报告。

**交付状态（2026-11-28）**：Phase 0–5 已完成并通过测试。Phase 5 包含 DICOM 匿名化入库、Study/Series/Instance、预览、Orthanc/DICOMweb/OHIF、模型注册表与 TorchScript 异步分割推理（权重由使用者提供，未附带临床模型）。详见 [PROJECT_STATUS.md](PROJECT_STATUS.md)。

---

## 2. 功能清单

| 功能 | 状态 | 说明 |
| --- | --- | --- |
| JWT 登录、用户与角色（admin/researcher/reviewer/viewer） | ✅ 已实现并通过测试 | 密码使用 bcrypt，API 全量鉴权 |
| 患者与就诊档案 | ✅ 已实现并通过测试 | 伪匿名患者编号 |
| 文档上传与校验 | ✅ 已实现并通过测试 | PDF/PNG/JPEG/TIFF/BMP、大小限制、真实内容校验、SHA-256 |
| PDF 多页渲染与文本层提取 | ✅ 已实现并通过测试 | pypdfium2/PDFium；保留逐行 bbox |
| 图片 OCR | ✅ 已实现并通过测试 | RapidOCR PP-OCRv4，真实推理 |
| 逐页识别结果与坐标 | ✅ 已实现并通过测试 | 统一 Block 模型与 provenance |
| 表格提取 | ⚠️ 部分实现 | 规整行列的版面聚类；合并单元格/无边框/跨页未覆盖 |
| 医疗字段候选 | ⚠️ 部分实现 | 正则候选 + 来源追溯，必须人工复核 |
| 人工复核与修订 | ✅ 已实现并通过测试 | 追加式修订、审核通过/驳回、审计日志 |
| JSON / CSV 导出 | ✅ 已实现并通过测试 | 含原始结果、修订覆盖值与完整性检查 |
| Dashboard / 系统状态 | ✅ 已实现并通过测试 | 全部来自真实 API |
| Docker CPU/GPU 编排 | ✅ 已实现并通过本地验证 | 镜像构建成功，Compose 全栈启动；GPU OCR 在 GTX 1060 上验证 |
| ECG 数字化 | ✅ 已实现并通过测试 | 12 导联合成图端到端：网格标定、OCR 导联识别、波形提取、R 波/心率、工作站与 JSON/CSV/NPZ 导出；真实手机照片未验证 |
| 体温单识别 | ✅ 已实现并通过测试 | 支持结构化图表与目标医院版式（7 天 × 6 时段、三纵轴、底部符号图例、血压行）；曲线/时间/血压已抽取，测量类型可人工确认；真实扫描泛化仍有限 |
| DICOM 解析与脱敏 | ✅ 已实现并通过测试 | 匿名化入库、Study/Series/Instance API、像素预览、DICOM 下载 |
| Orthanc 集成 | ✅ 已实现并通过本地验证 | Compose 部署 Orthanc 1.13 + DICOMweb；匿名 DICOM 上传/状态验证 |
| TorchScript 影像推理 | ✅ 已实现并通过测试 | TorchScript 2D 适配器、Celery/local 异步任务、叠加图与 NPZ 掩膜；Docker torch-worker 的 CPU/CUDA 任务均已验证；测试使用合成模型，未附带临床权重 |
| OHIF 查看器 | ⚠️ 部分验证 | 由 Orthanc OHIF 插件提供；DICOMweb 与启动 URL 已验证，交互加载因共享 Basic Auth 未自动化 |

状态定义：✅ 已实现并通过测试；⚠️ 部分实现或未在目标环境验证；🟡 仅有接口/契约或算法原语；❌ 尚未实现。

---

## 3. 系统架构

```text
┌─────────────────────────────────────────────────────────────────────┐
│ React + Ant Design 工作站 (Vite)                                    │
│  Dashboard · 文档/OCR · 复核 · 患者 · ECG/体温单/影像（状态页）      │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ HTTPS / JSON / multipart
┌──────────────────────────────▼──────────────────────────────────────┐
│ FastAPI API（分层：API → Application Service → Domain → Infra）      │
│  JWT + RBAC · 审计 · 文档/任务/复核/导出 · 系统能力检测                │
└───────┬──────────────────┬──────────────────┬───────────────────────┘
        │                  │                  │
┌───────▼───────┐  ┌───────▼───────┐  ┌───────▼───────────────────────┐
│ PostgreSQL    │  │ Redis + Celery│  │ MinIO / 本地文件存储抽象       │
│ 业务与审计    │  │ 任务队列      │  │ 原始文件、页面图像             │
└───────────────┘  └───────┬───────┘  └───────────────────────────────┘
                           │
        ┌──────────────────┼──────────────────┬─────────────────────┐
┌───────▼───────┐  ┌───────▼───────┐  ┌───────▼───────┐  ┌──────────▼──────┐
│ ocr-worker    │  │ ecg-worker    │  │ chart-worker  │  │ torch-worker    │
│ RapidOCR      │  │ 队列/占位     │  │ 队列/占位     │  │ 可选，无权重    │
└───────────────┘  └───────────────┘  └───────────────┘  └─────────────────┘
```

关键设计决策记录在 [`docs/architecture/`](docs/architecture/)：

- API 层不包含业务逻辑；服务层与仓储层分离；
- 不同推理环境独立镜像，不把 PaddlePaddle / PyTorch / MONAI 塞进同一环境；
- OCR 任务通过 `TaskDispatcher` 抽象，本地开发用线程，部署用 Celery；
- 所有结构化结果绑定来源（文件、页、区域、bbox、引擎、算法版本）；
- GPU 能力检测只报告可验证的事实，不可用时明确报错。

---

## 4. 技术栈（实际锁定版本）

| 层 | 技术 | 版本 |
| --- | --- | --- |
| 前端 | React | 19.3.1 |
| | TypeScript / Vite | 6.0.3 / 8.4.0 |
| | Ant Design | 6.7.2 |
| | TanStack Query / Zustand | 5.108.4 / 5.1.0 |
| | React Router / Axios | 7.18.7 / 1.21.1 |
| | ECharts / Konva | 6.1.0 / 10.11.0 |
| 后端 | Python | 3.10.11（验证环境） |
| | FastAPI / Uvicorn | 0.162.5 / 0.54.0 |
| | Pydantic / pydantic-settings | 2.14.4 / 2.15.0 |
| | SQLAlchemy / Alembic | 2.0.58 / 1.20.1 |
| | PostgreSQL（部署） / SQLite（本地） | 16 / 文件数据库 |
| | Celery / Redis | 5.7.0 / 7 |
| | MinIO | RELEASE.2024-12-18 |
| OCR | RapidOCR（PP-OCRv4 ONNX） | rapidocr-onnxruntime 1.4.4 |
| | onnxruntime | 1.23.2 |
| 文档 | pypdfium2 (PDFium) | 5.15.2 |
| 测试/质量 | pytest / Ruff / mypy / ESLint / Vitest | 9.2.0 / 0.17.6 / 2.4.1 / 10.15.0 / 5.1.2 |

完整依赖与许可证见 [THIRD_PARTY_DEPENDENCIES.md](THIRD_PARTY_DEPENDENCIES.md)。

---

## 5. 界面截图

本 README **不提供伪造截图或性能数据**。发布版将补充真实界面截图。当前可按下方快速开始启动，查看实际工作台、文档识别、复核与系统状态页面。

本版本已在真实浏览器中手工验证：登录 → 文档上传（自动提交 OCR）→ 逐页原图与识别框 → 候选字段 → 人工修订 → 审核通过，浏览器控制台无错误。未保存截图，也未使用模拟数据。

界面预览（文字描述）：

- 工作台：文档/任务/复核统计、任务状态图、真实 GPU 与 OCR 设备状态、服务健康、能力清单；
- 文档工作站：上传区域、任务状态、逐页图像 + 识别框、块列表、字段修订、候选字段、表格、原始文本；
- 复核工作站：待复核列表、通过/驳回、修订历史；
- 系统状态：运行时、OCR 引擎、GPU 检测、模块完成度。

---

## 6. 环境要求

**本地开发**

- Python 3.10–3.12（已在 3.10.11 验证）
- Node.js ≥ 20（已在 24.14 验证）、npm ≥ 10
- 可选：NVIDIA GPU + 驱动（仅启用 GPU OCR 时需要）

**Docker 部署**

- Docker Engine / Docker Desktop + Compose v2
- CPU 模式：建议 ≥ 4 GB 内存、≥ 5 GB 可用磁盘
- GPU 模式：NVIDIA 驱动 + NVIDIA Container Toolkit；OCR GPU 需要 CUDA 12.x 兼容运行时（镜像基于 CUDA 12.4 / cuDNN 9）

---

## 7. GPU 部署

```bash
cp .env.example .env
# 编辑 .env：设置强随机 MEDATLAS_SECRET_KEY、POSTGRES_PASSWORD、
# MINIO_ROOT_PASSWORD、MEDATLAS_BOOTSTRAP_ADMIN_PASSWORD
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d --build
```

GPU 模式下：

- `ocr-worker` 使用 `infrastructure/docker/Dockerfile.ocr-worker-gpu`（CUDA 12.4 + onnxruntime-gpu）；
- API 仍为 CPU 镜像；
- `torch-worker` 为可选 profile，且**不包含任何模型权重**，影像推理尚未实现；
- 启动后运行 `python scripts/check_gpu.py` 并查看 `/system` 页面，确认 OCR 实际设备是否为 `cuda`。

无法确认 GPU 可用时，系统会报告 CPU 或明确错误，不会伪装 GPU 推理成功。

**已验证（2026-11-28）**：在本机 GTX 1060 6GB / 驱动 581.57 上构建并启动 GPU 栈，OCR worker 的 ONNX Runtime 实际 session providers 为 `CUDAExecutionProvider`，纯图片文档 OCR 成功（8 行文字，平均置信度约 0.955），任务审计记录 `device=cuda`。

---

## 8. CPU 部署

```bash
cp .env.example .env
# 修改密钥与密码
docker compose -f docker-compose.yml -f docker-compose.cpu.yml up -d --build
# 或（docker-compose.yml 默认即 CPU）：
docker compose up -d --build
```

启动后：

- 前端：<http://localhost:5173>
- API：<http://localhost:8000>
- OpenAPI：<http://localhost:8000/docs>
- MinIO Console：<http://localhost:9001>

首次启动时，若设置了 `MEDATLAS_BOOTSTRAP_ADMIN_PASSWORD` 且用户表为空，会创建管理员。请登录后立即修改密码。

> 已在本地验证 CPU/GPU Compose 全栈（2026-11-28）：API、前端、PostgreSQL、Redis、MinIO、Celery worker 均可启动，GPU OCR 使用 `CUDAExecutionProvider` 实际推理。CI 中的镜像构建仍需在推送后由 GitHub Actions 确认。

---

## 9. 开发环境搭建

### 9.1 后端

```powershell
# 仓库根目录
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt -r backend/requirements-dev.txt

# 初始化数据库并创建管理员（密码写入 data/initial_admin.txt，仅首次）
python scripts/init_database.py --create-admin

# 启动 API
cd backend
..\.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

Linux/macOS 将 `.venv\Scripts\python` 替换为 `.venv/bin/python`。

默认本地配置：SQLite（`data/medatlas.db`）、本地文件存储（`data/storage`）、线程调度器（无需 Redis）。生产式部署使用 PostgreSQL + Redis + MinIO + Celery。

### 9.2 前端

```bash
cd frontend
npm install
npm run dev
```

访问 <http://localhost:5173>，使用初始化脚本创建的管理员登录。

### 9.3 数据库迁移

```bash
cd backend
python -m alembic upgrade head
```

开发环境首次启动时，若 SQLite 数据库不存在，API 会自动建表（仅 `development` 环境）。生产环境必须显式执行迁移。

### 9.4 从零开始的验证流程

1. 启动后端和前端，登录；
2. 打开「文档工作站」，上传一份真实、**已获授权**的医疗文档（或先用测试生成的合成 PDF）；
3. 自动/手动提交 OCR；
4. 在文档工作站查看逐页原图、识别框、置信度、候选字段；
5. 以复核员身份修订字段并审核通过；
6. 导出 JSON/CSV，核对 `reviewed_text` 与修订原因。

> 测试与演示必须使用合成数据或许可证允许的数据。不要上传真实患者数据到未授权的环境。

---

## 10. API 文档

- 运行时 OpenAPI / Swagger UI：`/docs`
- ReDoc：`/redoc`
- OpenAPI JSON：`/openapi.json`
- 端点说明与示例：[`docs/api/README.md`](docs/api/README.md)
- 健康检查：`GET /health`、`GET /health/ready`
- 系统能力清单：`GET /api/v1/system/info`、`GET /api/v1/system/features`

---

## 11. 测试方式

```bash
# 后端（含 API、OCR、权限、ECG 算法、DICOM、质量检查）
.venv/Scripts/python -m pytest -q

# 端到端烟雾测试（需先启动 API）
.venv/Scripts/python scripts/smoke_test.py --password "<管理员密码>"

# 前端
cd frontend
npm test
npm run lint
npm run typecheck
npm run build

# 后端静态检查
.venv/Scripts/python -m ruff check backend modules tests scripts
.venv/Scripts/python -m ruff format --check backend modules tests scripts
.venv/Scripts/python -m mypy backend/app
```

测试使用合成 PDF、合成图像、合成 ECG 信号和合成 DICOM 对象；标注真实执行状态，不使用“只检查 HTTP 200”的伪测试。

---

## 12. 开源许可证

项目代码采用 [Apache License 2.0](LICENSE)。

**代码许可证不自动覆盖第三方模型权重、训练数据和依赖。** 使用前请核对：

- [THIRD_PARTY_DEPENDENCIES.md](THIRD_PARTY_DEPENDENCIES.md)
- [MODEL_LICENSES.md](MODEL_LICENSES.md)
- [DATASETS.md](DATASETS.md)

---

## 13. 免责声明

1. 本项目是研究与工程平台，不是医疗器械，不提供临床诊断。
2. OCR、字段候选、ECG 测量和影像分析均为辅助输出，必须人工复核。
3. 使用者负责数据合规：知情同意、去标识化、访问控制、审计与保留策略。
4. 不得将本项目用于未经授权的患者数据处理或临床决策。
5. 项目不对识别错误、数据丢失或使用后果承担法律责任。

---

## 14. 贡献方式

请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)、[SECURITY.md](SECURITY.md) 与 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)。提交功能时：

- 明确标注完成状态，禁止用假数据或空数组冒充算法输出；
- 为核心模块提供真实输入输出与自动化测试；
- 更新 `PROJECT_STATUS.md` 与相关架构决策记录；
- 保持模块边界、类型标注和依赖版本锁定。

开发路线图：[ROADMAP.md](ROADMAP.md)。
