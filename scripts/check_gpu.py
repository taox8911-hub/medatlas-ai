#!/usr/bin/env python
"""Detect NVIDIA GPUs, driver/CUDA reporting and inference providers.

Exits 0 when a GPU is detected.  Exits 2 in CPU-only mode (not an error for the
CPU deployment), so callers can branch on the result.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))
sys.path.insert(0, str(REPO_ROOT))

from app.services.system_service import gpu_status  # noqa: E402


def main() -> int:
    status = gpu_status()
    print(json.dumps(status, indent=2, ensure_ascii=False))
    ocr_gpu = status.get("ocr_engine_device") == "cuda"
    if not status.get("nvidia_smi_available"):
        print("\nNo NVIDIA GPU detected. CPU mode is available.", file=sys.stderr)
        return 2
    if not ocr_gpu:
        print(
            "\nGPU detected, but OCR is not using CUDA. Install onnxruntime-gpu in the "
            "ocr-worker image to enable GPU OCR. Detection is not the same as GPU inference.",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
