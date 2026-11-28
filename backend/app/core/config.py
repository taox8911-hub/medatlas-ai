"""Application configuration.

All values can be overridden with environment variables prefixed with
``MEDATLAS_`` (see ``.env.example``).  Never commit real secrets.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = REPO_ROOT / "backend"
DEFAULT_DEV_SECRET = "dev-only-change-me-medatlas-insecure-secret"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), ".env"),
        env_prefix="MEDATLAS_",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- application -----------------------------------------------------
    app_name: str = "MedAtlas AI"
    app_version: str = "0.1.0"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # --- authentication --------------------------------------------------
    secret_key: str = DEFAULT_DEV_SECRET
    access_token_expire_minutes: int = 8 * 60
    jwt_algorithm: str = "HS256"

    # --- database --------------------------------------------------------
    database_url: str = "sqlite:///./data/medatlas.db"
    database_echo: bool = False

    # --- file storage ----------------------------------------------------
    storage_backend: Literal["local", "minio"] = "local"
    data_dir: str = "./data"
    storage_local_dir: str = "./data/storage"
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "medatlas"
    minio_secret_key: str = "medatlas-secret"
    minio_bucket: str = "medatlas"
    minio_secure: bool = False
    max_upload_mb: int = 50

    # --- task dispatch ---------------------------------------------------
    task_dispatcher: Literal["local", "celery"] = "local"
    local_worker_threads: int = 2
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    # --- OCR -------------------------------------------------------------
    ocr_engine: str = "rapidocr"
    ocr_min_text_chars: int = 20
    ocr_render_dpi: int = 200
    ocr_device: Literal["auto", "cpu", "cuda"] = "auto"
    ocr_max_image_pixels: int = 40_000_000

    # --- models / gpu ----------------------------------------------------
    models_dir: str = "./models"
    gpu_enabled: bool = True
    # Slices per forward pass. 1 is the safe default for 6 GB cards such as the
    # GTX 1060; raise it only after watching peak memory on the target GPU.
    gpu_batch_size: int = 1
    # Release cached CUDA blocks after each batch so a long series run does not
    # grow the reserved pool. Costs time; disable for throughput benchmarks.
    gpu_empty_cache: bool = True

    # --- medical imaging -------------------------------------------------
    orthanc_enabled: bool = False
    orthanc_url: str = "http://localhost:8042"
    orthanc_username: str = ""
    orthanc_password: str = ""
    ohif_base_url: str = ""

    # --- bootstrap -------------------------------------------------------
    bootstrap_admin_username: str = "admin"
    bootstrap_admin_password: str = ""
    bootstrap_admin_email: str = "admin@example.invalid"

    @field_validator("environment", mode="before")
    @classmethod
    def _lower_environment(cls, value: str) -> str:
        return str(value).lower()

    @field_validator("gpu_batch_size")
    @classmethod
    def _positive_gpu_batch_size(cls, value: int) -> int:
        if value < 1:
            raise ValueError("MEDATLAS_GPU_BATCH_SIZE must be >= 1.")
        return value

    @field_validator("database_url")
    @classmethod
    def _absolute_sqlite_path(cls, value: str) -> str:
        prefix = "sqlite:///"
        if value.startswith(prefix) and not value.startswith("sqlite:////"):
            raw = value[len(prefix) :]
            if raw and not Path(raw).is_absolute() and raw != ":memory:":
                resolved = (REPO_ROOT / raw).resolve()
                resolved.parent.mkdir(parents=True, exist_ok=True)
                return f"{prefix}{resolved.as_posix()}"
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def data_path(self) -> Path:
        # Resolve relative paths against the repository root so that the API,
        # workers and scripts agree regardless of the current directory.
        raw = Path(self.data_dir)
        return raw if raw.is_absolute() else (REPO_ROOT / raw).resolve()

    @property
    def storage_dir(self) -> Path:
        raw = Path(self.storage_local_dir)
        return raw if raw.is_absolute() else (REPO_ROOT / raw).resolve()

    @property
    def models_path(self) -> Path:
        raw = Path(self.models_dir)
        return raw if raw.is_absolute() else (REPO_ROOT / raw).resolve()

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    def validate_runtime(self) -> None:
        """Fail fast on unsafe production configuration."""
        if self.environment == "production":
            if (
                self.secret_key == DEFAULT_DEV_SECRET
                or len(self.secret_key) < 32
                or self.secret_key.lower().startswith(("replace-", "change-me", "changeme"))
            ):
                raise RuntimeError(
                    "MEDATLAS_SECRET_KEY must be set to a strong random value (>=32 chars) "
                    "in production; placeholder values are rejected."
                )
            if self.debug:
                raise RuntimeError("MEDATLAS_DEBUG must be false in production.")


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.data_path.mkdir(parents=True, exist_ok=True)
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    settings.models_path.mkdir(parents=True, exist_ok=True)
    return settings


settings = get_settings()
