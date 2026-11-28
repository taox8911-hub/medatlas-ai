"""Adapter for the standard Chinese hospital vital-sign chart layout.

Target layout (validated against the provided de-identified sample):

- 7 days × 6 four-hour columns (03/07/11/15/19/23), 42 columns
- date row plus printed admission date
- three left axes: respiration (10–70), pulse (20–160), temperature (34–42)
- pain score row at the bottom
- curves: temperature (blue X), pulse/heart-rate (red markers), respiration
  (black dots), pain (blue P)
- legend along the bottom edge
- blood-pressure table row below the plot

This adapter is intentionally separate from the generic structured-chart
pipeline. It never invents a missing curve and reports unresolved heart-rate /
temperature-type details as warnings.
"""

from __future__ import annotations

import datetime
import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np

from modules.common import Provenance, QualityInsufficientError
from modules.medical_chart.temperature import TemperaturePoint
from modules.medical_chart.temperature.pipeline import (
    ChartLegendEntry,
    TemperatureAnalysisOptions,
    TemperatureRecord,
    _classify_label,
    _measurement_type,
    _ocr_lines,
    detect_chart_grid,
)
from modules.ocr.engines import OCREngine

HOSPITAL_ALGORITHM_VERSION = "hospital_vitals_pipeline_v1"
TIME_PATTERN = (3, 7, 11, 15, 19, 23)


@dataclass
class _Axis:
    name: str
    values: list[float]
    ys: list[float]
    slope: float
    intercept: float
    confidence: float

    def y_for(self, value: float) -> float:
        return (value - self.intercept) / self.slope

    def value_at(self, y: float) -> float:
        return self.slope * y + self.intercept

    def to_dict(self) -> dict[str, Any]:
        return {
            "method": "ocr_axis_labels_hospital",
            "min": min(self.values),
            "max": max(self.values),
            "labels": sorted(set(self.values)),
            "confidence": round(self.confidence, 3),
        }


def _uniform_columns(vertical: list[float]) -> list[float]:
    return _uniform_chain(vertical, min_spacing=25, max_spacing=80, min_count=30)


def _uniform_chain(
    values: list[float], *, min_spacing: float, max_spacing: float, min_count: int
) -> list[float]:
    if len(values) < 10:
        raise QualityInsufficientError("Hospital chart has too few grid lines.")
    diffs = np.diff(values)
    median = float(np.median(diffs))
    if not min_spacing <= median <= max_spacing:
        raise QualityInsufficientError("Hospital chart grid spacing is not in the expected range.")
    chains: list[list[float]] = []
    chain = [values[0]]
    for left, right in zip(values[:-1], values[1:], strict=True):
        if 0.85 * median <= right - left <= 1.15 * median:
            chain.append(right)
        else:
            chains.append(chain)
            chain = [right]
    chains.append(chain)
    chain = max(chains, key=len)
    if len(chain) < min_count:
        raise QualityInsufficientError("Hospital chart grid could not be isolated.")
    return chain


def _fit_axis(name: str, samples: list[tuple[float, float]]) -> _Axis | None:
    if len(samples) < 4 or len({value for _y, value in samples}) < 4:
        return None
    ys = np.array([item[0] for item in samples], dtype=float)
    values = np.array([item[1] for item in samples], dtype=float)
    slope, intercept = np.polyfit(ys, values, 1)
    if slope >= 0:
        return None
    residual = float(np.max(np.abs(values - (slope * ys + intercept))))
    confidence = max(0.2, min(0.95, 0.95 - residual * 0.15))
    return _Axis(name, values.tolist(), ys.tolist(), float(slope), float(intercept), confidence)


def _axes_from_ocr(
    lines: list[dict[str, Any]], plot_left: float, image_height: float
) -> dict[str, _Axis]:
    labels: list[tuple[float, float, float]] = []  # x center, y center, value
    for line in lines:
        text = line["text"].strip().replace(",", ".")
        if not re.fullmatch(r"\d{1,3}(?:\.\d)?", text):
            continue
        value = float(text)
        x_center = (line["bbox"][0] + line["bbox"][2]) / 2
        y_center = (line["bbox"][1] + line["bbox"][3]) / 2
        if x_center >= plot_left - 5 or value > 200:
            continue
        labels.append((x_center, y_center, value))
    if not labels:
        raise QualityInsufficientError("No axis labels were recognised on the hospital chart.")

    def pick(predicate: Callable[[float, float, float], bool]) -> list[tuple[float, float]]:
        return [(y, value) for x, y, value in labels if predicate(x, y, value)]

    temp_samples = pick(lambda x, y, v: x >= plot_left * 0.68 and 33 <= v <= 43)
    pain_samples = pick(
        lambda x, y, v: x >= plot_left * 0.2 and y > image_height * 0.58 and 0 <= v <= 10
    )
    pulse_samples = pick(
        lambda x, y, v: plot_left * 0.56 <= x < plot_left * 0.72 and 15 <= v <= 200
    )
    respiration_samples = pick(
        lambda x, y, v: plot_left * 0.35 <= x < plot_left * 0.55 and 5 <= v <= 80
    )
    axes: dict[str, _Axis] = {}
    for name, samples in (
        ("temperature", temp_samples),
        ("pulse", pulse_samples),
        ("respiration", respiration_samples),
        ("pain", pain_samples),
    ):
        axis = _fit_axis(name, samples)
        if axis:
            axes[name] = axis
    if "temperature" not in axes:
        raise QualityInsufficientError("Hospital chart temperature axis was not recognised.")
    if "pulse" not in axes:
        raise QualityInsufficientError("Hospital chart pulse axis was not recognised.")
    return axes


def _remove_grid_lines(mask: np.ndarray) -> np.ndarray:
    horizontal = cv2.morphologyEx(
        mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (90, 1))
    )
    vertical = cv2.morphologyEx(
        mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 90))
    )
    cleaned = cv2.subtract(mask, cv2.bitwise_or(horizontal, vertical))
    return cleaned


def _color_mask(image: np.ndarray, color: str) -> np.ndarray:
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    hue, saturation, value = cv2.split(hsv)
    if color == "blue":
        mask = (hue >= 95) & (hue <= 135) & (saturation >= 200) & (value >= 40)
    elif color == "blue_pain":
        mask = (hue >= 95) & (hue <= 135) & (saturation >= 145) & (value >= 40)
    elif color == "red":
        mask = ((hue <= 12) | (hue >= 168)) & (saturation >= 200) & (value >= 80)
    elif color == "black":
        mask = (value <= 80) & (saturation <= 80)
    else:
        raise ValueError(color)
    return mask.astype(np.uint8) * 255


def _extract_series(
    image: np.ndarray,
    columns: list[float],
    axis: _Axis,
    color: str,
    *,
    y_min: float,
    y_max: float,
    x_offset: float,
) -> tuple[list[TemperaturePoint], float]:
    mask = _color_mask(image, color)
    mask = _remove_grid_lines(mask)
    window_radius = 28 if color == "blue_pain" else 10
    points: list[TemperaturePoint] = []
    for index, column in enumerate(columns):
        local_x = int(round(column - x_offset))
        left = max(0, local_x - window_radius)
        right = min(mask.shape[1], local_x + window_radius + 1)
        window = mask[int(y_min) : int(y_max), left:right]
        rows = np.flatnonzero(window.any(axis=1))
        if color == "blue_pain":
            rows = rows[rows < max(0, window.shape[0] - 12)]
        if rows.size == 0:
            continue
        y = y_min + float(np.median(rows))
        value = axis.value_at(y)
        points.append(
            TemperaturePoint(
                series=axis.name,
                value=round(float(value), 3),
                unit={"temperature": "°C", "pulse": "bpm", "respiration": "/min", "pain": "score"}[
                    axis.name
                ],
                column_index=index,
                pixel_x=round(float(column), 2),
                pixel_y=round(float(y), 2),
            )
        )
    coverage = len(points) / max(1, len(columns))
    return points, coverage


def _dates_and_times(
    lines: list[dict[str, Any]], columns: list[float], plot_top: float
) -> tuple[list[str], list[str]]:
    warnings: list[str] = []
    start_date: datetime.date | None = None
    for line in lines:
        if line["bbox"][1] > plot_top:
            continue
        match = re.search(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})", line["text"])
        if match:
            try:
                start_date = datetime.date(
                    int(match.group(1)), int(match.group(2)), int(match.group(3))
                )
                break
            except ValueError:
                continue
    if start_date is None:
        raise QualityInsufficientError("Hospital chart start date was not recognised.")
    days = len(columns) // 6
    if len(columns) % 6 != 0:
        warnings.append(
            f"Time grid has {len(columns)} columns, not a multiple of 6; using the first "
            f"{days * 6} columns for date/time construction."
        )
        columns = columns[: days * 6]
    timestamps: list[str] = []
    times: list[str] = []
    for index in range(days):
        for hour in TIME_PATTERN:
            date = start_date + datetime.timedelta(days=index)
            timestamps.append(f"{date.isoformat()}T{hour:02d}:00")
            times.append(f"{hour:02d}:00")
    # Verify the printed time headers, but keep the standard 4-hour grid if OCR is partial.
    time_labels = 0
    for line in lines:
        text = line["text"].strip()
        if not re.fullmatch(r"\d{1,2}", text):
            continue
        y_center = (line["bbox"][1] + line["bbox"][3]) / 2
        if not plot_top - 100 <= y_center <= plot_top:
            continue
        if int(text) in TIME_PATTERN:
            time_labels += 1
    if time_labels < 6:
        warnings.append(
            "Few printed time headers were recognised; used standard 03/07/11/15/19/23 grid."
        )
    return timestamps, warnings


def _legend_entries(
    lines: list[dict[str, Any]], image: np.ndarray, plot_bottom: float
) -> list[ChartLegendEntry]:
    entries: list[ChartLegendEntry] = []
    for line in lines:
        if line["bbox"][1] < plot_bottom - 5:
            continue
        series = _classify_label(line["text"])
        if series is None:
            continue
        if any(entry.series == series for entry in entries):
            continue
        x0, y0, x1, y1 = line["bbox"]
        left = max(0, int(x1) + 2)
        right = min(image.shape[1], int(x1) + 70)
        patch = image[int(y0) : int(y1) + 4, left:right]
        color = [0, 0, 0]
        if patch.size:
            hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)
            colored = (hsv[:, :, 1] > 100) & (hsv[:, :, 2] > 60)
            if np.count_nonzero(colored) >= 5:
                pixels_bgr = patch[colored]
                median = np.median(pixels_bgr, axis=0)
                color = [int(median[2]), int(median[1]), int(median[0])]
        entries.append(
            ChartLegendEntry(
                series=series,
                label=line["text"],
                color_rgb=color,
                swatch_bbox=[float(x0), float(y0), float(x1), float(y1)],
            )
        )
    return entries


def _blood_pressure(
    lines: list[dict[str, Any]],
    columns: list[float],
    timestamps: list[str],
    plot_bottom: float,
) -> tuple[list[dict[str, Any]], list[str]]:
    warnings: list[str] = []
    points: list[dict[str, Any]] = []
    for line in lines:
        if "/" not in line["text"]:
            continue
        if "血压" in line["text"]:
            continue
        for match in re.finditer(r"(\d{2,3})\s*/\s*(\d{2,3})", line["text"]):
            systolic, diastolic = int(match.group(1)), int(match.group(2))
            if not (70 <= systolic <= 250 and 30 <= diastolic <= 150):
                continue
            x_center = (line["bbox"][0] + line["bbox"][2]) / 2
            column = int(np.argmin([abs(x_center - x) for x in columns]))
            day = min(column // 6, max(0, len(timestamps) // 6 - 1))
            timestamp = timestamps[day * 6] if timestamps else None
            points.append(
                {
                    "systolic": systolic,
                    "diastolic": diastolic,
                    "unit": "mmHg",
                    "column_index": column,
                    "timestamp": timestamp.split("T")[0] if timestamp else None,
                    "source_text": line["text"],
                    "bbox": line["bbox"],
                }
            )
    if points:
        warnings.append(
            "Blood-pressure cells contain multiple readings; only the date is associated, "
            "not the exact time of day."
        )
    return points, warnings


def analyze_hospital_vitals(
    image_bytes: bytes,
    *,
    source_document_id: str,
    page_number: int = 1,
    options: TemperatureAnalysisOptions | None = None,
    ocr_engine: OCREngine | None = None,
) -> TemperatureRecord:
    options = options or TemperatureAnalysisOptions()
    image = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise QualityInsufficientError("Hospital vital-sign chart could not be decoded.")
    grid_bbox, vertical, horizontal, grid_info = detect_chart_grid(image)
    columns = _uniform_columns(vertical)
    while len(columns) % 6 != 0 and len(columns) > 30:
        columns = columns[1:]
    if len(columns) < 30 or len(columns) % 6 != 0:
        raise QualityInsufficientError(
            f"Hospital layout expects 30–48 time columns divisible by 6; found {len(columns)}."
        )
    plot_left = columns[0]
    if ocr_engine is None:
        from modules.ocr.engines import create_engine

        ocr_engine = create_engine("rapidocr", "auto")
    lines = _ocr_lines(ocr_engine, image)
    axes = _axes_from_ocr(lines, plot_left, image.shape[0])
    plot_top = min(min(axis.ys) for axis in axes.values()) - 60
    plot_bottom = max(max(axis.ys) for axis in axes.values()) + 25
    timestamps, time_warnings = _dates_and_times(lines, columns, plot_top)
    warnings: list[str] = ["Hospital layout adapter used.", *time_warnings]
    if len(timestamps) != len(columns):
        warnings.append("Time label count does not match grid column count.")
    legend = _legend_entries(lines, image, plot_bottom)
    if not legend:
        warnings.append("Bottom legend was not recognised; curves are extracted by chart colour.")

    series: dict[str, list[TemperaturePoint]] = {}
    palette = {
        "temperature": ("blue", axes["temperature"]),
        "pulse": ("red", axes["pulse"]),
    }
    if "respiration" in axes:
        palette["respiration"] = ("black", axes["respiration"])
    if "pain" in axes:
        palette["pain"] = ("blue_pain", axes["pain"])
    coverage_by_series: dict[str, float] = {}
    for name, (color, axis) in palette.items():
        y_low = axis.y_for(max(axis.values))
        y_high = axis.y_for(min(axis.values))
        y_low, y_high = sorted(
            [
                max(plot_top, y_low),
                min(plot_bottom, y_high),
            ]
        )
        points, coverage = _extract_series(
            image,
            columns,
            axis,
            color,
            y_min=y_low,
            y_max=y_high,
            x_offset=0,
        )
        for point in points:
            point.timestamp = (
                timestamps[point.column_index] if point.column_index < len(timestamps) else None
            )
        series[name] = points
        coverage_by_series[name] = coverage
        if coverage < 0.35:
            warnings.append(
                f"{name} curve coverage is only {coverage:.0%}; repeated extraction may be needed."
            )

    # Pain uses the same blue as temperature; restrict by axis y range (already applied).
    if "pain" in series:
        warnings.append(
            "Pain markers use the same blue as temperature; extraction is y-range separated."
        )
    measurement_type, type_info = _infer_temperature_type(
        lines, image, plot_bottom, series.get("temperature", [])
    )
    if measurement_type == "unknown":
        warnings.append(
            "Temperature measurement type could not be matched to the legend symbols; reported as unknown."
        )
    if any("心率" in entry.label for entry in legend) and any(
        "脉搏" in entry.label for entry in legend
    ):
        warnings.append(
            "Pulse and heart-rate markers share the red curve; they are not separated in this version."
        )
    bp_points, bp_warnings = _blood_pressure(lines, columns, timestamps, plot_bottom)
    warnings.extend(bp_warnings)

    total_points = sum(len(points) for points in series.values())
    if total_points == 0:
        raise QualityInsufficientError("No hospital vital-sign curves could be extracted.")
    return TemperatureRecord(
        id=str(uuid.uuid4()),
        source_document_id=source_document_id,
        page_number=page_number,
        measurement_type=measurement_type,
        series=series,
        legend=legend,
        axis={
            "chart_bbox": grid_bbox,
            "grid": grid_info,
            "temperature": axes["temperature"].to_dict(),
            "pulse": axes["pulse"].to_dict(),
            "respiration": axes["respiration"].to_dict() if "respiration" in axes else {},
            "pain": axes["pain"].to_dict() if "pain" in axes else {},
            "temperature_type": type_info,
        },
        timestamps=timestamps[: len(columns)],
        blood_pressure=bp_points,
        image_quality={
            "score": round(
                min(1.0, grid_info["confidence"]) * 0.4
                + min(1.0, total_points / (len(columns) * max(1, len(series)))) * 0.6,
                3,
            ),
            "grid_confidence": grid_info["confidence"],
            "columns": len(columns),
            "rows": len(horizontal),
            "points": total_points,
            "measurement_type": measurement_type,
            "missing_timestamps": 0,
            "coverage": {key: round(value, 3) for key, value in coverage_by_series.items()},
        },
        warnings=warnings,
        provenance=Provenance(
            algorithm=HOSPITAL_ALGORITHM_VERSION,
            algorithm_version=HOSPITAL_ALGORITHM_VERSION,
            parameters={
                "layout": "hospital_7day_6slot",
                "columns": len(columns),
                "days": len(columns) // 6,
            },
        ),
    )


def _shape_descriptor(patch: np.ndarray, *, remove_line: bool) -> np.ndarray | None:
    mask = _color_mask(patch, "blue")
    if remove_line:
        mask = cv2.morphologyEx(
            mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        )
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    contour = max(contours, key=cv2.contourArea)
    if cv2.contourArea(contour) < 10:
        return None
    x, y, w, h = cv2.boundingRect(contour)
    if w < 5 or h < 5:
        return None
    crop = mask[y : y + h, x : x + w]
    return cv2.resize(crop, (32, 32), interpolation=cv2.INTER_NEAREST)


def _shape_score(a: np.ndarray, b: np.ndarray) -> float:
    a_bool = a > 0
    b_bool = b > 0
    intersection = np.count_nonzero(a_bool & b_bool)
    union = np.count_nonzero(a_bool | b_bool)
    return intersection / union if union else 0.0


def _infer_temperature_type(
    lines: list[dict[str, Any]],
    image: np.ndarray,
    plot_bottom: float,
    temperature_points: list[TemperaturePoint],
) -> tuple[str, dict[str, Any]]:
    templates: list[tuple[str, str, np.ndarray]] = []
    for line in lines:
        if line["bbox"][1] < plot_bottom - 5:
            continue
        measurement_type = _measurement_type(line["text"])
        if measurement_type == "unknown":
            continue
        x0, y0, x1, y1 = (int(round(v)) for v in line["bbox"])
        patch = image[max(0, y0 - 6) : y1 + 8, x1 + 2 : min(image.shape[1], x1 + 90)]
        descriptor = _shape_descriptor(patch, remove_line=False)
        if descriptor is not None:
            templates.append((measurement_type, line["text"], descriptor))
    curve_descriptor = None
    best_count = -1
    for point in temperature_points[:20]:
        x, y = int(point.pixel_x), int(point.pixel_y)
        patch = image[max(0, y - 26) : y + 27, max(0, x - 26) : x + 27]
        mask = _color_mask(patch, "blue")
        count = int(np.count_nonzero(mask))
        if count < 30:
            continue
        candidate = _shape_descriptor(patch, remove_line=True)
        if candidate is not None and count > best_count:
            curve_descriptor = candidate
            best_count = count
    if curve_descriptor is None or not templates:
        return "unknown", {"method": "marker_template", "reason": "no templates or curve marker"}
    scores = [
        (measurement_type, label, _shape_score(curve_descriptor, template))
        for measurement_type, label, template in templates
    ]
    scores.sort(key=lambda item: item[2], reverse=True)
    best = scores[0]
    second_score = scores[1][2] if len(scores) > 1 else 0.0
    if best[2] < 0.45 or best[2] - second_score < 0.06:
        return "unknown", {
            "method": "marker_template",
            "scores": [(item[0], round(item[2], 3)) for item in scores],
            "reason": "ambiguous marker match",
        }
    return best[0], {
        "method": "marker_template",
        "label": best[1],
        "score": round(best[2], 3),
        "scores": [(item[0], round(item[2], 3)) for item in scores],
    }
