"""DICOM pixel preview rendering (real pixel data, no placeholder images)."""

from __future__ import annotations

from io import BytesIO
from typing import Any

import numpy as np
from PIL import Image

from modules.common import CorruptInputError
from modules.medical_imaging.dicom import read_dicom


def render_preview(
    data: bytes, *, window_center: float | None = None, window_width: float | None = None
) -> tuple[bytes, dict[str, Any]]:
    metadata, dataset = read_dicom(data)
    if not metadata.has_pixel_data:
        raise CorruptInputError("DICOM object has no pixel data to preview.")
    try:
        pixels = dataset.pixel_array
    except Exception as exc:
        raise CorruptInputError(
            "DICOM pixel data could not be decoded (unsupported transfer syntax or codec)."
        ) from exc
    if pixels.ndim == 4:
        pixels = pixels[0]
    array = np.asarray(pixels, dtype=np.float64)
    if array.ndim == 3 and array.shape[-1] not in {3, 4}:
        # Multi-frame grayscale: show first frame.
        array = array[0]
    slope = float(getattr(dataset, "RescaleSlope", 1.0) or 1.0)
    intercept = float(getattr(dataset, "RescaleIntercept", 0.0) or 0.0)
    array = array * slope + intercept

    if array.ndim == 3 and array.shape[-1] in {3, 4}:
        rgb = array[:, :, :3]
        if rgb.max() <= 1.0:
            rgb = rgb * 255.0
        output = np.clip(rgb, 0, 255).astype(np.uint8)
        photometric = "RGB"
    else:
        photometric = (metadata.photometric_interpretation or "MONOCHROME2").upper()
        center = window_center
        width = window_width
        if center is None and getattr(dataset, "WindowCenter", None) is not None:
            try:
                value = dataset.WindowCenter
                center = float(value[0] if isinstance(value, (list, tuple)) else value)
            except (TypeError, ValueError):
                center = None
        if width is None and getattr(dataset, "WindowWidth", None) is not None:
            try:
                value = dataset.WindowWidth
                width = float(value[0] if isinstance(value, (list, tuple)) else value)
            except (TypeError, ValueError):
                width = None
        if center is not None and width and width > 0:
            low = center - width / 2
            high = center + width / 2
        else:
            low = float(np.percentile(array, 1))
            high = float(np.percentile(array, 99))
        if high <= low:
            high = low + 1.0
        normalized = np.clip((array - low) / (high - low), 0, 1)
        if photometric == "MONOCHROME1":
            normalized = 1.0 - normalized
        output = (normalized * 255).astype(np.uint8)
    image = Image.fromarray(output)
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue(), {
        "rows": int(output.shape[0]),
        "columns": int(output.shape[1]),
        "photometric_interpretation": photometric,
        "window": [float(low), float(high)] if "low" in locals() and "high" in locals() else None,
        "anonymized": True,
    }
