"""Model-driven medical image inference.

The adapter is deliberately model-specific and weight-driven:

- the model is a TorchScript module (exported from MONAI/PyTorch);
- weights must exist on disk and are never downloaded here;
- the input is a real DICOM series stack;
- output masks and overlays are stored and returned with model/runtime metadata.

A synthetic model is used only in tests. It is not a clinical model.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pydicom
from PIL import Image

from modules.common import EngineUnavailableError, QualityInsufficientError


@dataclass
class SeriesVolume:
    array: np.ndarray  # [slices, height, width], float32
    instance_ids: list[str]
    spacing: list[float] = field(default_factory=list)
    photometric: str = "MONOCHROME2"


@dataclass
class InferenceOutput:
    mask: np.ndarray
    overlay_png: bytes
    mask_npz: bytes
    metadata: dict[str, Any]


def load_series_volume(instances: list[dict[str, Any]]) -> SeriesVolume:
    """Load anonymised DICOM bytes from storage descriptors into a volume."""
    slices: list[np.ndarray] = []
    instance_ids: list[str] = []
    spacing: list[float] = []
    photometric = "MONOCHROME2"
    for item in instances:
        try:
            dataset = pydicom.dcmread(BytesIO(item["data"]))
            pixels = dataset.pixel_array
        except Exception as exc:
            raise QualityInsufficientError(
                f"DICOM pixel decoding failed for instance {item['id']}: {exc}"
            ) from exc
        pixels = np.asarray(pixels, dtype=np.float32)
        if pixels.ndim == 4:
            pixels = pixels[0]
        start = len(slices)
        if pixels.ndim == 3 and pixels.shape[-1] not in {3, 4}:
            for frame in pixels:
                slices.append(frame)
                instance_ids.append(item["id"])
        elif pixels.ndim == 3 and pixels.shape[-1] in {3, 4}:
            raise QualityInsufficientError(
                "Color DICOM series are not supported by the grayscale segmentation adapter."
            )
        else:
            slices.append(pixels)
            instance_ids.append(item["id"])
        slope = float(getattr(dataset, "RescaleSlope", 1.0) or 1.0)
        intercept = float(getattr(dataset, "RescaleIntercept", 0.0) or 0.0)
        for index in range(start, len(slices)):
            slices[index] = slices[index] * slope + intercept
        photometric = str(getattr(dataset, "PhotometricInterpretation", photometric))
        try:
            thickness = float(getattr(dataset, "SliceThickness", 1.0) or 1.0)
        except (TypeError, ValueError):
            thickness = 1.0
        spacing.extend([thickness] * (len(slices) - start))
    if not slices:
        raise QualityInsufficientError("No DICOM slices were available for inference.")
    shapes = {slice_.shape for slice_ in slices}
    if len(shapes) != 1:
        raise QualityInsufficientError("DICOM slices do not share the same dimensions.")
    volume = np.stack(slices, axis=0)
    if photometric.upper() == "MONOCHROME1":
        volume = volume.max() - volume
    return SeriesVolume(volume, instance_ids, spacing, photometric)


def _load_torchscript(weight_path: str, device: str):
    try:
        import torch
    except ImportError as exc:  # pragma: no cover - deployment guard
        raise EngineUnavailableError(
            "TorchScript inference requires PyTorch in the imaging worker."
        ) from exc
    path = Path(weight_path)
    if not path.is_file():
        raise EngineUnavailableError(f"Model weights not found: {weight_path}")
    if device == "cuda" and not torch.cuda.is_available():
        raise EngineUnavailableError(
            "CUDA inference was requested but torch.cuda.is_available() is false."
        )
    try:
        model = torch.jit.load(str(path), map_location=device)
        model.eval()
    except Exception as exc:
        raise EngineUnavailableError(f"TorchScript model could not be loaded: {exc}") from exc
    return model


def run_torchscript_segmentation(
    volume: SeriesVolume,
    *,
    weight_path: str,
    input_size: tuple[int, int] = (256, 256),
    threshold: float = 0.5,
    apply_sigmoid: bool = True,
    device: str = "auto",
    max_slices: int = 256,
    batch_size: int = 1,
    empty_cache: bool = True,
) -> InferenceOutput:
    import torch

    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    model = _load_torchscript(weight_path, device)
    if not 0.0 < threshold < 1.0:
        raise QualityInsufficientError("Threshold must be between 0 and 1.")
    # A batch size below 1 would silently stall the loop; clamp instead.
    batch_size = max(1, int(batch_size))
    use_cuda = str(device).startswith("cuda")
    array = volume.array
    if array.shape[0] > max_slices:
        raise QualityInsufficientError(
            f"Series has {array.shape[0]} slices; the demo adapter limit is {max_slices}."
        )
    low = float(np.percentile(array, 1))
    high = float(np.percentile(array, 99))
    if high <= low:
        high = low + 1.0
    normalized = np.clip((array - low) / (high - low), 0, 1).astype(np.float32)
    masks: list[np.ndarray] = []
    with torch.no_grad():
        for start in range(0, normalized.shape[0], batch_size):
            chunk = normalized[start : start + batch_size]
            batch_array = np.stack(
                [
                    cv2.resize(
                        image,
                        (int(input_size[0]), int(input_size[1])),
                        interpolation=cv2.INTER_LINEAR,
                    )
                    for image in chunk
                ]
            )
            tensor = torch.from_numpy(batch_array).unsqueeze(1).to(device)
            prediction = _first_output(model(tensor))
            prediction = prediction.detach().float().cpu().numpy()
            prediction = _slice_batch(prediction, batch_array.shape[0])
            for offset in range(prediction.shape[0]):
                per_slice = prediction[offset]
                if apply_sigmoid:
                    per_slice = 1.0 / (1.0 + np.exp(-per_slice))
                mask = (per_slice >= threshold).astype(np.uint8) * 255
                mask = cv2.resize(
                    mask,
                    (array.shape[2], array.shape[1]),
                    interpolation=cv2.INTER_NEAREST,
                )
                masks.append(mask)
            if use_cuda and empty_cache:
                # Release cached blocks between batches: a 6 GB card cannot hold
                # the whole series' activations, and the pool otherwise grows.
                torch.cuda.empty_cache()
    mask_stack = np.stack(masks, axis=0)
    middle = mask_stack.shape[0] // 2
    slice_image = normalized[middle]
    rgb = np.stack([(slice_image * 255).astype(np.uint8)] * 3, axis=-1)
    overlay = rgb.copy()
    overlay[mask_stack[middle] > 0] = [255, 70, 70]
    overlay_png = _png(overlay)
    mask_buffer = BytesIO()
    np.savez_compressed(
        mask_buffer,
        mask=mask_stack,
        volume_sha256=hashlib.sha256(array.tobytes()).hexdigest(),
    )
    positive_fraction = float(np.count_nonzero(mask_stack) / mask_stack.size)
    metadata = {
        "adapter": "torchscript_2d",
        "device": device,
        "weight_path": weight_path,
        "input_size": list(input_size),
        "threshold": threshold,
        "apply_sigmoid": apply_sigmoid,
        "batch_size": batch_size,
        "empty_cache": bool(use_cuda and empty_cache),
        "slices": int(mask_stack.shape[0]),
        "height": int(mask_stack.shape[1]),
        "width": int(mask_stack.shape[2]),
        "positive_fraction": round(positive_fraction, 6),
        "normalization_percentiles": [low, high],
        "volume_sha256": hashlib.sha256(array.tobytes()).hexdigest(),
        "clinical": False,
        "disclaimer": (
            "Model output is research software output. It is not a diagnosis or a "
            "validated medical device result and requires expert review."
        ),
    }
    return InferenceOutput(mask_stack, overlay_png, mask_buffer.getvalue(), metadata)


def _first_output(prediction: Any) -> Any:
    """Unwrap the common TorchScript return containers."""
    if isinstance(prediction, (tuple, list)):
        prediction = prediction[0]
    if isinstance(prediction, dict):
        prediction = next(iter(prediction.values()))
    return prediction


def _slice_batch(prediction: np.ndarray, expected: int) -> np.ndarray:
    """Normalise a model output to ``[slices, height, width]``.

    TorchScript modules in the wild return ``[B, 1, H, W]``, ``[B, H, W]`` or a
    bare ``[H, W]`` for single-slice input. Channel or batch mismatches are
    rejected instead of being reshaped into a plausible-looking mask.
    """
    while prediction.ndim > 3 and prediction.shape[1] == 1:
        prediction = prediction[:, 0]
    if prediction.ndim == 2 and expected == 1:
        prediction = prediction[np.newaxis]
    if prediction.ndim == 4 and prediction.shape[1] == 1:
        prediction = prediction[:, 0]
    elif prediction.ndim == 4 and prediction.shape[1] > 1:
        raise QualityInsufficientError(
            "Segmentation output has "
            f"{prediction.shape[1]} channels; only single-channel output is supported."
        )
    if prediction.ndim != 3 or prediction.shape[0] != expected:
        raise QualityInsufficientError(
            f"Unexpected segmentation output shape: {prediction.shape} for a batch of {expected}."
        )
    return prediction


def _png(array: np.ndarray) -> bytes:
    image = Image.fromarray(array)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def result_metadata_json(metadata: dict[str, Any]) -> str:
    return json.dumps(metadata, ensure_ascii=False)
