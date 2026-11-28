"""GPU, dependency and feature-status detection.

Nothing in this module fabricates capability: when a provider or binary is not
present, the report says so.
"""

from __future__ import annotations

import functools
import platform
import re
import shutil
import subprocess
import sys
import time
from typing import Any

from sqlalchemy import text

from app.core.config import settings
from app.storage import probe_storage


def _run(command: list[str], timeout: int = 10) -> tuple[bool, str]:
    if not shutil.which(command[0]):
        return False, f"{command[0]} not found on PATH"
    try:
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=timeout, check=False
        )
        return result.returncode == 0, (result.stdout or result.stderr).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)


def nvidia_smi_info() -> dict[str, Any]:
    ok, output = _run(
        [
            "nvidia-smi",
            "--query-gpu=name,driver_version,memory.total,compute_cap",
            "--format=csv,noheader,nounits",
        ]
    )
    if not ok:
        return {
            "available": False,
            "error": output,
            "gpus": [],
            "driver_version": None,
        }
    gpus = []
    for line in output.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) >= 4:
            gpus.append(
                {
                    "name": parts[0],
                    "driver_version": parts[1],
                    "memory_total_mb": int(parts[2]) if parts[2].isdigit() else None,
                    "compute_capability": parts[3],
                }
            )
    _, header = _run(["nvidia-smi"])
    cuda_version = None
    match = re.search(r"CUDA Version:\s*([0-9.]+)", header)
    if match:
        cuda_version = match.group(1)
    else:
        for token in header.replace("|", " ").split():
            if token[:3] in {"11.", "12.", "13."}:
                cuda_version = token
                break
    return {
        "available": bool(gpus),
        "gpus": gpus,
        "driver_version": gpus[0]["driver_version"] if gpus else None,
        "cuda_version_reported_by_driver": cuda_version,
        "error": None,
    }


def onnxruntime_info() -> dict[str, Any]:
    try:
        import onnxruntime as ort

        return {
            "installed": True,
            "version": getattr(ort, "__version__", None),
            "available_providers": list(ort.get_available_providers()),
        }
    except Exception as exc:
        return {"installed": False, "version": None, "available_providers": [], "error": str(exc)}


def torch_info() -> dict[str, Any]:
    try:
        import torch

        return {
            "installed": True,
            "version": getattr(torch, "__version__", None),
            "cuda_available": bool(torch.cuda.is_available()),
            "device_count": int(torch.cuda.device_count()) if torch.cuda.is_available() else 0,
            "source": "api",
        }
    except Exception:
        return {
            "installed": False,
            "version": None,
            "cuda_available": False,
            "device_count": 0,
            "source": "api",
        }


_TORCH_STATUS_CACHE: dict[str, Any] = {"checked_at": 0.0, "value": None}
_TORCH_STATUS_TTL_S = 60.0


def _worker_torch_status() -> dict[str, Any]:
    from app.workers.celery_app import celery_app

    result = celery_app.send_task("medatlas.torch.health", queue="imaging")
    # Importing torch inside the worker takes ~7 s on a cold process.
    payload = result.get(timeout=12.0)
    if not isinstance(payload, dict):
        raise ValueError(f"Unexpected torch worker payload: {payload!r}")
    return payload


def torch_runtime_status(force: bool = False) -> dict[str, Any]:
    """Return the torch/CUDA runtime that actually runs imaging inference.

    In Celery deployments inference lives in the optional torch worker, so the
    API must not report its own CPU-only environment as the imaging runtime.
    """
    now = time.time()
    cached = _TORCH_STATUS_CACHE.get("value")
    if (
        not force
        and cached is not None
        and now - float(_TORCH_STATUS_CACHE.get("checked_at", 0.0)) < _TORCH_STATUS_TTL_S
    ):
        return cached

    if settings.task_dispatcher == "celery":
        try:
            value = _worker_torch_status()
        except Exception as exc:
            value = {
                "installed": False,
                "version": None,
                "cuda_available": False,
                "device_count": 0,
                "source": "worker",
                "error": (
                    "The optional torch worker is not running (docker compose "
                    f"--profile torch up -d torch-worker): {exc}"
                ),
            }
    else:
        value = torch_info()

    _TORCH_STATUS_CACHE["checked_at"] = now
    _TORCH_STATUS_CACHE["value"] = value
    return value


@functools.lru_cache(maxsize=1)
def _engine_health_cached(engine_name: str) -> dict[str, Any]:
    from modules.ocr.engines import create_engine

    try:
        engine = create_engine(engine_name, settings.ocr_device)
        health = engine.health_check()
        return {
            "available": health.available,
            "engine": health.engine,
            "version": health.version,
            "device": health.device,
            "details": health.details,
            "source": "api",
        }
    except Exception as exc:
        return {
            "available": False,
            "engine": engine_name,
            "version": None,
            "device": "none",
            "details": {"error": str(exc)},
            "source": "api",
        }


_OCR_STATUS_CACHE: dict[str, Any] = {"checked_at": 0.0, "value": None}
_OCR_STATUS_TTL_S = 30.0


def _worker_ocr_status() -> dict[str, Any]:
    from app.workers.celery_app import celery_app

    result = celery_app.send_task("medatlas.ocr.health", queue="ocr")
    payload = result.get(timeout=10.0)
    if not isinstance(payload, dict):
        raise ValueError(f"Unexpected worker health payload: {payload!r}")
    return payload


def ocr_engine_status(force: bool = False) -> dict[str, Any]:
    """Return the OCR engine status.

    In Celery deployments the engine lives in the worker, so the API asks the
    worker over the task queue instead of probing its own CPU-only environment.
    The result is cached briefly because loading ONNX models is not free.
    """
    now = time.time()
    cached = _OCR_STATUS_CACHE.get("value")
    if (
        not force
        and cached is not None
        and now - float(_OCR_STATUS_CACHE.get("checked_at", 0.0)) < _OCR_STATUS_TTL_S
    ):
        return cached

    if settings.task_dispatcher == "celery":
        try:
            value = _worker_ocr_status()
        except Exception as exc:
            value = {
                "available": False,
                "engine": settings.ocr_engine,
                "version": None,
                "device": "unknown",
                "details": {
                    "error": (
                        "OCR worker health check failed. The worker may be starting, busy, "
                        f"or unreachable: {exc}"
                    )
                },
                "source": "worker",
            }
    else:
        value = _engine_health_cached(settings.ocr_engine)

    _OCR_STATUS_CACHE["checked_at"] = now
    _OCR_STATUS_CACHE["value"] = value
    return value


def gpu_status() -> dict[str, Any]:
    smi = nvidia_smi_info()
    ort = onnxruntime_info()
    torch = torch_runtime_status()
    ocr = ocr_engine_status()
    ocr_source = ocr.get("source")
    worker_gpu = ocr.get("gpu") if isinstance(ocr.get("gpu"), dict) else None
    if not smi.get("available") and worker_gpu and worker_gpu.get("available"):
        smi = worker_gpu
    worker_providers = (ocr.get("details") or {}).get("onnxruntime_providers")
    if ocr_source == "worker" and worker_providers:
        ort = {
            "installed": True,
            "version": ocr.get("onnxruntime_version"),
            "available_providers": worker_providers,
            "source": "worker",
        }
    cuda_provider = "CUDAExecutionProvider" in ort.get("available_providers", [])
    actual_ocr_device = ocr.get("device", "none")
    imaging_device = (
        "cuda"
        if torch.get("cuda_available")
        else "cpu"
        if torch.get("installed")
        else "unavailable"
    )
    notes = [
        "A host CUDA Toolkit version is not equivalent to the CUDA runtime inside a container.",
        "The OCR runtime uses onnxruntime; GPU OCR requires onnxruntime-gpu.",
        "PyTorch/MONAI imaging inference runs only in the optional torch-worker image.",
    ]
    if torch.get("error"):
        notes.append(str(torch["error"]))
    elif torch.get("device_name"):
        notes.append(
            f"Imaging runtime: torch {torch.get('version')} on {torch['device_name']} "
            f"(CC {torch.get('compute_capability')})."
        )
    return {
        "gpus": smi.get("gpus", []),
        "nvidia_driver_version": smi.get("driver_version"),
        "cuda_version_reported_by_driver": smi.get("cuda_version_reported_by_driver"),
        "nvidia_smi_available": smi.get("available", False),
        "nvidia_smi_error": smi.get("error"),
        "onnxruntime": ort,
        "torch": torch,
        "cuda_execution_provider_available": cuda_provider,
        "ocr_engine": ocr.get("engine"),
        "ocr_engine_available": ocr.get("available"),
        "ocr_engine_device": actual_ocr_device,
        "ocr_engine_source": ocr_source,
        "actual_inference_devices": {
            "ocr": actual_ocr_device,
            "medical_imaging": imaging_device,
        },
        "notes": notes,
    }


def services_status(db=None) -> dict[str, Any]:
    status: dict[str, Any] = {}
    started = time.perf_counter()
    try:
        if db is not None:
            db.execute(text("SELECT 1"))
        status["database"] = {"ok": True, "detail": settings.database_url.split("://")[0]}
    except Exception as exc:
        status["database"] = {"ok": False, "error": str(exc)}
    status["database"]["latency_ms"] = round((time.perf_counter() - started) * 1000, 2)

    status["storage"] = probe_storage()

    if settings.task_dispatcher == "celery":
        try:
            import redis

            client = redis.Redis.from_url(settings.redis_url, socket_connect_timeout=1)
            client.ping()
            status["redis"] = {"ok": True}
        except Exception as exc:
            status["redis"] = {"ok": False, "error": str(exc)}
    else:
        status["redis"] = {
            "ok": True,
            "detail": "not required in local dispatcher mode",
        }

    status["orthanc"] = {
        "ok": True,
        "detail": "optional; not configured",
        "configured": False,
    }
    return status


def system_environment() -> dict[str, Any]:
    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
    }
