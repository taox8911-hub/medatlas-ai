"""Generic MONAI adapter contract (legacy).

No model weights are bundled or downloaded automatically. The supported
inference path in this release is the model-specific ``torchscript_2d`` adapter
in :mod:`modules.medical_imaging.inference`; this generic MONAI entry point still
fails explicitly rather than pretending to run a model.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from modules.common import EngineUnavailableError, ModuleNotImplementedError


@dataclass
class ModelSpec:
    name: str
    task_type: str
    version: str
    framework: str = "monai"
    weight_path: str | None = None
    license: str | None = None
    source_url: str | None = None
    input_channels: int = 1
    spatial_dims: int = 3
    metadata: dict[str, Any] = field(default_factory=dict)


def runtime_status() -> dict[str, Any]:
    status: dict[str, Any] = {
        "torch": False,
        "torch_version": None,
        "cuda_available": False,
        "monai": False,
        "monai_version": None,
    }
    try:
        import torch

        status["torch"] = True
        status["torch_version"] = getattr(torch, "__version__", None)
        status["cuda_available"] = bool(torch.cuda.is_available())
    except ImportError:
        pass
    try:
        import monai

        status["monai"] = True
        status["monai_version"] = getattr(monai, "__version__", None)
    except ImportError:
        pass
    return status


def run_segmentation(spec: ModelSpec, _image_path: str | Path) -> Any:
    """Run a registered MONAI model.  Unavailable prerequisites are explicit."""
    status = runtime_status()
    if not status["torch"] or not status["monai"]:
        raise EngineUnavailableError(
            "MONAI inference requires torch and monai in the torch-worker "
            f"environment (torch not installed: {not status['torch']}, "
            f"monai not installed: {not status['monai']})."
        )
    if not spec.weight_path:
        raise EngineUnavailableError(
            f"Model '{spec.name}' has no weight path configured. Model weights are "
            "never downloaded automatically."
        )
    if not Path(spec.weight_path).is_file():
        raise EngineUnavailableError(
            f"Model weights not found: {spec.weight_path}. Run scripts/download_models.py "
            "with explicit confirmation."
        )
    raise ModuleNotImplementedError(
        "The generic MONAI sliding-window inference adapter is not implemented in "
        "this release; model-specific adapters must be registered explicitly."
    )


def segmentation_to_overlay(mask: Any) -> dict[str, Any]:
    raise ModuleNotImplementedError(
        "Segmentation overlay generation is not implemented until a real model "
        "adapter produces masks."
    )
