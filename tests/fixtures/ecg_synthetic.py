"""Synthetic 12-lead ECG image generator for tests.

The generated image has a pink grid, black traces and printed lead labels. It is
not a clinical ECG; the waveform is a deterministic synthetic beat used only to
verify digitisation, calibration and measurement behavior.
"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

import numpy as np
from PIL import Image, ImageDraw, ImageFont

LEADS = [
    ["I", "aVR", "V1", "V4"],
    ["II", "aVL", "V2", "V5"],
    ["III", "aVF", "V3", "V6"],
]
AMPLITUDES = {
    "I": 0.8,
    "II": 1.05,
    "III": 0.55,
    "aVR": -0.9,
    "aVL": 0.4,
    "aVF": 0.7,
    "V1": 0.5,
    "V2": 1.2,
    "V3": 1.5,
    "V4": 1.3,
    "V5": 1.0,
    "V6": 0.8,
}


@dataclass
class SyntheticECG:
    png: bytes
    width: int
    height: int
    small_grid_px: int
    paper_speed_mm_s: float
    gain_mm_mv: float
    heart_rate_bpm: float
    lead_boxes: dict[str, list[int]]


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in (
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    ):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def _beat(t: np.ndarray, beat_time: float, amplitude: float) -> np.ndarray:
    def gaussian(center: float, width: float, scale: float) -> np.ndarray:
        return scale * np.exp(-((t - center) ** 2) / (2 * width**2))

    return (
        gaussian(beat_time + 0.18, 0.025, 0.08)
        + gaussian(beat_time + 0.34, 0.010, -0.12)
        + gaussian(beat_time + 0.38, 0.008, 1.0)
        + gaussian(beat_time + 0.42, 0.012, -0.25)
        + gaussian(beat_time + 0.62, 0.055, 0.22)
    ) * amplitude


def build_synthetic_ecg(
    *,
    heart_rate_bpm: float = 75.0,
    width: int = 3040,
    height: int = 1480,
    margin_x: int = 80,
    margin_y: int = 80,
    col_width: int = 720,
    row_height: int = 420,
    small_grid_px: int = 8,
) -> SyntheticECG:
    image = Image.new("RGB", (width, height), (255, 249, 247))
    draw = ImageDraw.Draw(image)
    small = (247, 186, 186)
    large = (238, 156, 156)
    for x in range(margin_x, width, small_grid_px):
        draw.line([(x, 0), (x, height)], fill=small, width=1)
    for y in range(margin_y, height, small_grid_px):
        draw.line([(0, y), (width, y)], fill=small, width=1)
    for x in range(margin_x, width, small_grid_px * 5):
        draw.line([(x, 0), (x, height)], fill=large, width=2)
    for y in range(margin_y, height, small_grid_px * 5):
        draw.line([(0, y), (width, y)], fill=large, width=2)

    font = _font(40)
    small_font = _font(24)
    draw.text((margin_x + 6, 22), "25 mm/s   10 mm/mV", fill=(40, 40, 40), font=small_font)
    lead_boxes: dict[str, list[int]] = {}
    for row, names in enumerate(LEADS):
        for col, name in enumerate(names):
            label_x = margin_x + col * col_width
            label_y = margin_y + row * row_height
            draw.text((label_x + 4, label_y + 2), name, fill=(10, 10, 10), font=font)
            bbox = draw.textbbox((label_x + 4, label_y + 2), name, font=font)
            lead_boxes[name] = [int(bbox[0]), int(bbox[1]), int(bbox[2]), int(bbox[3])]

            trace_width = col_width - 16
            baseline = label_y + 250
            x_values = np.arange(label_x, label_x + trace_width)
            total_seconds = trace_width * 0.005  # 25 mm/s, 8 px/mm
            t = np.arange(trace_width) * 0.005
            values = np.zeros(trace_width)
            period = 60.0 / heart_rate_bpm
            for beat_time in np.arange(0.25, total_seconds, period):
                values += _beat(t, beat_time, AMPLITUDES[name])
            values += 0.03 * np.sin(2 * np.pi * 0.25 * t)
            pixels = baseline - values * 10 * small_grid_px
            points = list(zip(x_values.tolist(), pixels.tolist(), strict=True))
            draw.line(points, fill=(15, 15, 15), width=2, joint="curve")

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return SyntheticECG(
        png=buffer.getvalue(),
        width=width,
        height=height,
        small_grid_px=small_grid_px,
        paper_speed_mm_s=25.0,
        gain_mm_mv=10.0,
        heart_rate_bpm=heart_rate_bpm,
        lead_boxes=lead_boxes,
    )
