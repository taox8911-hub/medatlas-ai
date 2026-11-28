"""Vital-sign / temperature chart digitisation pipeline.

Implemented for structured colour charts with a visible grid, printed dates and
legend. The pipeline does not guess the measurement type: if the legend does not
identify axillary/oral/rectal/tympanic, the type is `unknown`.

Pipeline:
1. grid/plot-area detection from long horizontal/vertical lines
2. optional OCR-based temperature-axis calibration (fallback: explicit ranges)
3. legend OCR + colour swatch detection, measurement-type parsing
4. per-series colour extraction at each time column
5. date/time mapping, blood-pressure text extraction, quality and warnings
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

from modules.common import MedAtlasModuleError, Provenance, QualityInsufficientError
from modules.medical_chart.temperature import (
    TemperaturePoint,
)
from modules.ocr.engines import OCREngine

ALGORITHM_VERSION = "temperature_chart_pipeline_v1"

SERIES_KEYWORDS = {
    "temperature": (
        "体温",
        "温度",
        "TEMP",
        "TEMPERATURE",
        "腋温",
        "口温",
        "肛温",
        "耳温",
        "AXILLARY",
        "ORAL",
        "RECTAL",
    ),
    "pulse": ("脉搏", "心率", "PULSE", "HEART RATE", "HR"),
    "respiration": ("呼吸", "RESP", "RESPIRATION"),
    "pain": ("疼痛", "PAIN", "NRS"),
    "blood_pressure": ("血压", "BLOOD PRESSURE", "BP"),
}

MEASUREMENT_KEYWORDS = (
    ("axillary", ("腋温", "腋下", "AXILLARY")),
    ("oral", ("口温", "口腔", "ORAL")),
    ("rectal", ("肛温", "直肠", "RECTAL")),
    ("tympanic", ("耳温", "鼓膜", "TYMPANIC")),
)

DEFAULT_UNITS = {
    "temperature": "°C",
    "pulse": "bpm",
    "respiration": "/min",
    "pain": "score",
}


@dataclass
class TemperatureAnalysisOptions:
    temperature_min_c: float = 35.0
    temperature_max_c: float = 42.0
    pulse_min_bpm: float = 40.0
    pulse_max_bpm: float = 140.0
    respiration_min: float = 10.0
    respiration_max: float = 40.0
    pain_min: float = 0.0
    pain_max: float = 10.0
    measurement_type_override: str | None = None


@dataclass
class ChartLegendEntry:
    series: str
    label: str
    color_rgb: list[int]
    swatch_bbox: list[float]


@dataclass
class TemperatureRecord:
    id: str
    source_document_id: str
    page_number: int
    measurement_type: str
    series: dict[str, list[TemperaturePoint]]
    legend: list[ChartLegendEntry]
    axis: dict[str, Any]
    timestamps: list[str | None]
    blood_pressure: list[dict[str, Any]]
    image_quality: dict[str, Any]
    warnings: list[str]
    provenance: Provenance

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "source_document_id": self.source_document_id,
            "page_number": self.page_number,
            "measurement_type": self.measurement_type,
            "series": {
                name: [point.to_dict() for point in points] for name, points in self.series.items()
            },
            "legend": [
                {
                    "series": entry.series,
                    "label": entry.label,
                    "color_rgb": entry.color_rgb,
                    "swatch_bbox": entry.swatch_bbox,
                }
                for entry in self.legend
            ],
            "axis": self.axis,
            "timestamps": self.timestamps,
            "blood_pressure": self.blood_pressure,
            "image_quality": self.image_quality,
            "warnings": self.warnings,
            "provenance": self.provenance.to_dict(),
        }


def _decode(image_bytes: bytes) -> np.ndarray:
    image = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise QualityInsufficientError("Temperature chart image could not be decoded.")
    return image


def _cluster(values: list[float], tolerance: float = 5.0) -> list[float]:
    if not values:
        return []
    ordered = sorted(values)
    clusters: list[list[float]] = [[ordered[0]]]
    for value in ordered[1:]:
        if abs(value - clusters[-1][-1]) <= tolerance:
            clusters[-1].append(value)
        else:
            clusters.append([value])
    return [round(float(np.median(group)), 2) for group in clusters]


def detect_chart_grid(
    image: np.ndarray,
) -> tuple[list[int], list[float], list[float], dict[str, Any]]:
    """Return chart bbox, vertical line positions and horizontal line positions."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    height, width = gray.shape
    edges = cv2.Canny(gray, 40, 140)
    min_length = int(min(width, height) * 0.28)
    lines = cv2.HoughLinesP(
        edges,
        1,
        np.pi / 180,
        threshold=80,
        minLineLength=min_length,
        maxLineGap=30,
    )
    if lines is None:
        raise QualityInsufficientError("No chart grid was detected.")
    vertical: list[float] = []
    horizontal: list[float] = []
    for x1, y1, x2, y2 in lines.reshape(-1, 4):
        if abs(x1 - x2) <= 2 and abs(y1 - y2) >= min_length:
            vertical.append((x1 + x2) / 2)
        elif abs(y1 - y2) <= 2 and abs(x1 - x2) >= min_length:
            horizontal.append((y1 + y2) / 2)
    vertical = _cluster(vertical)
    horizontal = _cluster(horizontal)

    def fill_spacing(values: list[float]) -> list[float]:
        if len(values) < 3:
            return values
        diffs = np.diff(values)
        median = float(np.median(diffs))
        if median <= 0:
            return values
        filled = [values[0]]
        for left, right in zip(values[:-1], values[1:], strict=True):
            gap = right - left
            steps = max(1, int(round(gap / median)))
            for step in range(1, steps):
                filled.append(round(left + gap * step / steps, 2))
            filled.append(right)
        return filled

    vertical = fill_spacing(vertical)
    horizontal = fill_spacing(horizontal)
    # Keep the dominant contiguous grid ranges, ignoring stray long rules.
    if len(vertical) < 6 or len(horizontal) < 5:
        raise QualityInsufficientError(
            "Chart grid is incomplete: "
            f"{len(vertical)} vertical and {len(horizontal)} horizontal lines found."
        )
    x0, x1 = min(vertical), max(vertical)
    y0, y1 = min(horizontal), max(horizontal)
    if x1 - x0 < width * 0.3 or y1 - y0 < height * 0.3:
        raise QualityInsufficientError("Detected chart grid is too small to be usable.")
    bbox = [int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))]
    confidence = min(1.0, (len(vertical) + len(horizontal)) / 24.0)
    return (
        bbox,
        vertical,
        horizontal,
        {
            "method": "canny_hough_long_lines",
            "vertical_lines": vertical,
            "horizontal_lines": horizontal,
            "confidence": round(confidence, 3),
        },
    )


def _text_image(image: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    value = hsv[:, :, 2]
    saturation = hsv[:, :, 1]
    mask = (value < 120) & (saturation < 90)
    out = np.full(value.shape, 255, dtype=np.uint8)
    out[mask] = 0
    return out


def _classify_label(text: str) -> str | None:
    upper = text.upper()
    for series, keywords in SERIES_KEYWORDS.items():
        if any(keyword.upper() in upper for keyword in keywords):
            return series
    return None


def _measurement_type(label: str) -> str:
    upper = label.upper()
    for measurement_type, keywords in MEASUREMENT_KEYWORDS:
        if any(keyword.upper() in upper for keyword in keywords):
            return measurement_type
    return "unknown"


def _swatch_color(image: np.ndarray, bbox: list[float]) -> list[int] | None:
    x0, y0, x1, y1 = (int(round(v)) for v in bbox)
    left = max(0, x0 - 140)
    right = min(image.shape[1], x0 + 5)
    top = max(0, y0 - 12)
    bottom = min(image.shape[0], y1 + 12)
    patch = image[top:bottom, left:right]
    if patch.size == 0:
        return None
    hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)
    mask = (hsv[:, :, 1] > 70) & (hsv[:, :, 2] > 60)
    if np.count_nonzero(mask) < 8:
        return None
    pixels = patch[mask]
    median_bgr = np.median(pixels, axis=0)
    return [int(median_bgr[2]), int(median_bgr[1]), int(median_bgr[0])]


def _color_mask(image: np.ndarray, color_rgb: list[int]) -> np.ndarray:
    target = np.uint8([[color_rgb]])
    target_hsv = cv2.cvtColor(target, cv2.COLOR_RGB2HSV)[0, 0]
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    hue, saturation, value = cv2.split(hsv)
    target_hue = int(target_hsv[0])
    diff = np.abs(hue.astype(np.int16) - target_hue)
    diff = np.minimum(diff, 180 - diff)
    return ((diff <= 12) & (saturation >= 70) & (value >= 60)).astype(np.uint8) * 255


def _axis_range(series: str, options: TemperatureAnalysisOptions) -> tuple[float, float, str]:
    if series == "temperature":
        return options.temperature_min_c, options.temperature_max_c, "°C"
    if series == "pulse":
        return options.pulse_min_bpm, options.pulse_max_bpm, "bpm"
    if series == "respiration":
        return options.respiration_min, options.respiration_max, "/min"
    if series == "pain":
        return options.pain_min, options.pain_max, "score"
    raise ValueError(series)


def _ocr_lines(engine: OCREngine, image: np.ndarray) -> list[dict[str, Any]]:
    encoded, png = cv2.imencode(".png", _text_image(image))
    if not encoded:
        raise MedAtlasModuleError("Could not encode chart for text recognition.")
    lines = engine.extract(png.tobytes())
    return [
        {
            "text": line.text,
            "confidence": line.confidence or 0.0,
            "bbox": [float(v) for v in line.bbox],
        }
        for line in lines
    ]


def _timestamp_from_text(text: str) -> tuple[str | None, str | None]:
    match = re.search(
        r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?[T\s]+(\d{1,2}):(\d{2})",
        text,
    )
    if match:
        year, month, day, hour, minute = (int(v) for v in match.groups())
        timestamp = f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}"
        return timestamp, timestamp
    date_match = re.search(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?", text)
    time_match = re.search(r"(\d{1,2}):(\d{2})", text)
    date_text = (
        f"{int(date_match.group(1)):04d}-{int(date_match.group(2)):02d}-{int(date_match.group(3)):02d}"
        if date_match
        else None
    )
    time_text = (
        f"{int(time_match.group(1)):02d}:{int(time_match.group(2)):02d}" if time_match else None
    )
    return date_text, time_text


def _map_timestamp(
    lines: list[dict[str, Any]], columns: list[float], chart: list[int]
) -> tuple[list[str | None], list[int], list[str]]:
    warnings: list[str] = []
    dates: dict[int, str] = {}
    times: dict[int, str] = {}
    for line in lines:
        x_center = (line["bbox"][0] + line["bbox"][2]) / 2
        if line["bbox"][1] < chart[1]:
            continue
        # Blood-pressure rows contain "at 08:00" but are not axis timestamps.
        if "/" in line["text"] or "BP" in line["text"].upper() or "血压" in line["text"]:
            continue
        date_text, time_text = _timestamp_from_text(line["text"])
        if date_text is None and time_text is None:
            continue
        column = int(np.argmin([abs(x_center - x) for x in columns]))
        if date_text and "T" in date_text:
            dates[column] = date_text.split("T")[0]
            times[column] = date_text.split("T")[1]
        elif date_text and re.match(r"^\d{4}-\d{2}-\d{2}$", date_text):
            dates[column] = date_text
        elif time_text:
            times[column] = time_text
    timestamps: list[str | None] = []
    for index in range(len(columns)):
        if index in dates and index in times:
            timestamps.append(f"{dates[index]}T{times[index]}")
        elif index in dates:
            timestamps.append(dates[index])
        else:
            timestamps.append(None)
    if not any(timestamps):
        warnings.append("No printed dates/times were recognised; cross-page merge is disabled.")
        return timestamps, [], warnings

    # Fill gaps between readable date labels if the grid interval is consistent.
    parsed: dict[int, datetime.datetime] = {}
    for index, value in enumerate(timestamps):
        if value:
            try:
                parsed[index] = datetime.datetime.fromisoformat(value)
            except ValueError:
                continue
    inferred_indices: list[int] = []
    if len(parsed) >= 2:
        known = sorted(parsed)
        per_column: list[float] = []
        for left, right in zip(known[:-1], known[1:], strict=True):
            gap = right - left
            if gap <= 0:
                continue
            per_column.append((parsed[right] - parsed[left]).total_seconds() / gap)
        if per_column:
            median_step = float(np.median(per_column))
            spread = float(np.max(per_column) - np.min(per_column))
            if median_step > 0 and spread <= max(60.0, median_step * 0.01):
                step = datetime.timedelta(seconds=median_step)
                for index in range(len(timestamps)):
                    if timestamps[index]:
                        continue
                    nearest = min(known, key=lambda candidate: abs(candidate - index))
                    inferred = parsed[nearest] + step * (index - nearest)
                    timestamps[index] = inferred.isoformat(timespec="minutes")
                    inferred_indices.append(index)
                if inferred_indices:
                    warnings.append(
                        f"Inferred {len(inferred_indices)} timestamps from the regular grid "
                        "interval; verify against printed dates."
                    )
    if sum(1 for value in timestamps if value) < len(columns) // 2:
        warnings.append("Many time columns have no readable date/time.")
    return timestamps, inferred_indices, warnings


def _temperature_axis_from_ocr(
    lines: list[dict[str, Any]], chart: list[int], options: TemperatureAnalysisOptions
) -> tuple[Callable[[float], float] | None, dict[str, Any]]:
    samples: list[tuple[float, float]] = []
    for line in lines:
        if line["bbox"][2] > chart[0]:
            continue
        if not re.fullmatch(r"\d{2}(?:\.\d)?", line["text"].strip()):
            continue
        value = float(line["text"].strip())
        if not 34 <= value <= 43:
            continue
        y_center = (line["bbox"][1] + line["bbox"][3]) / 2
        samples.append((y_center, value))
    unique_values = {value for _y, value in samples}
    if len(samples) < 5 or len(unique_values) < 5:
        return None, {
            "method": "configured_range",
            "temperature_min_c": options.temperature_min_c,
            "temperature_max_c": options.temperature_max_c,
            "confidence": 0.5,
            "note": "Temperature axis labels were not reliably read; using configured range.",
        }
    ys = np.array([sample[0] for sample in samples], dtype=float)
    values = np.array([sample[1] for sample in samples], dtype=float)
    slope, intercept = np.polyfit(ys, values, 1)
    if slope >= 0:
        return None, {
            "method": "configured_range",
            "temperature_min_c": options.temperature_min_c,
            "temperature_max_c": options.temperature_max_c,
            "confidence": 0.5,
            "note": "Axis label order was not monotonic; using configured range.",
        }
    residual = float(np.max(np.abs(values - (slope * ys + intercept))))
    confidence = round(max(0.2, 0.9 - residual * 0.3), 3)

    def calibrate(y: float) -> float:
        return float(slope * y + intercept)

    return calibrate, {
        "method": "ocr_axis_labels",
        "slope": round(float(slope), 6),
        "intercept": round(float(intercept), 4),
        "labels": sorted(unique_values),
        "residual_max_c": round(residual, 3),
        "confidence": confidence,
    }


def analyze_temperature_chart(
    image_bytes: bytes,
    *,
    source_document_id: str,
    page_number: int = 1,
    options: TemperatureAnalysisOptions | None = None,
    ocr_engine: OCREngine | None = None,
) -> TemperatureRecord:
    """Try the structured-chart parser, then the hospital-layout adapter."""
    result: TemperatureRecord
    try:
        result = _analyze_structured_chart(
            image_bytes,
            source_document_id=source_document_id,
            page_number=page_number,
            options=options,
            ocr_engine=ocr_engine,
        )
    except QualityInsufficientError as structured_error:
        try:
            from modules.medical_chart.temperature.hospital_layout import (
                analyze_hospital_vitals,
            )

            result = analyze_hospital_vitals(
                image_bytes,
                source_document_id=source_document_id,
                page_number=page_number,
                options=options,
                ocr_engine=ocr_engine,
            )
        except Exception as hospital_error:
            raise QualityInsufficientError(
                f"{structured_error} | Hospital layout fallback: {hospital_error}"
            ) from hospital_error
    if options and options.measurement_type_override:
        result.measurement_type = options.measurement_type_override
        result.axis["temperature_type"] = {
            "method": "manual_override",
            "value": options.measurement_type_override,
        }
        result.warnings = [
            warning
            for warning in result.warnings
            if "measurement type could not be matched" not in warning
            and "not inferred from the symbol legend" not in warning
        ]
        result.warnings.append(
            f"Temperature measurement type manually confirmed as {options.measurement_type_override}."
        )
    return result


def _analyze_structured_chart(
    image_bytes: bytes,
    *,
    source_document_id: str,
    page_number: int = 1,
    options: TemperatureAnalysisOptions | None = None,
    ocr_engine: OCREngine | None = None,
) -> TemperatureRecord:
    options = options or TemperatureAnalysisOptions()
    image = _decode(image_bytes)
    chart, vertical, horizontal, grid_info = detect_chart_grid(image)
    x0, y0, x1, y1 = chart

    if ocr_engine is None:
        from modules.ocr.engines import create_engine

        ocr_engine = create_engine("rapidocr", "auto")
    lines = _ocr_lines(ocr_engine, image)
    warnings: list[str] = []

    legend: list[ChartLegendEntry] = []
    legend_labels: dict[str, str] = {}
    for line in lines:
        series = _classify_label(line["text"])
        if series is None or series == "blood_pressure":
            continue
        if line["bbox"][1] >= y0:
            continue
        color = _swatch_color(image, line["bbox"])
        if color is None:
            warnings.append(f"Legend colour for '{line['text']}' could not be sampled.")
            continue
        existing = next((entry for entry in legend if entry.series == series), None)
        if existing is not None:
            if line["confidence"] > 0.8:
                existing.label = line["text"]
            continue
        legend.append(
            ChartLegendEntry(
                series=series,
                label=line["text"],
                color_rgb=color,
                swatch_bbox=line["bbox"],
            )
        )
        legend_labels[series] = line["text"]
    if not any(entry.series == "temperature" for entry in legend):
        raise QualityInsufficientError(
            "Temperature curve legend could not be recognised. "
            "Provide a visible '体温/Axillary Temp' legend entry."
        )
    measurement_type = _measurement_type(legend_labels.get("temperature", ""))
    if measurement_type == "unknown":
        warnings.append("Temperature measurement type is unknown; no default was assumed.")

    timestamps, inferred_indices, time_warnings = _map_timestamp(lines, vertical, chart)
    warnings.extend(time_warnings)

    temp_calibrate, temp_axis = _temperature_axis_from_ocr(lines, chart, options)
    axis_info: dict[str, Any] = {
        "temperature": temp_axis,
        "pulse": {
            "method": "configured_range",
            "min": options.pulse_min_bpm,
            "max": options.pulse_max_bpm,
        },
        "respiration": {
            "method": "configured_range",
            "min": options.respiration_min,
            "max": options.respiration_max,
        },
        "pain": {
            "method": "configured_range",
            "min": options.pain_min,
            "max": options.pain_max,
        },
        "chart_bbox": chart,
        "grid": grid_info,
    }

    series_points: dict[str, list[TemperaturePoint]] = {}
    chart_image = image[y0:y1, x0:x1]
    for entry in legend:
        minimum, maximum, unit = _axis_range(entry.series, options)
        mask = _color_mask(chart_image, entry.color_rgb)
        points: list[TemperaturePoint] = []
        for index, column_x in enumerate(vertical):
            local_x = int(round(column_x - x0))
            left = max(0, local_x - 6)
            right = min(mask.shape[1], local_x + 7)
            window = mask[:, left:right]
            rows = np.flatnonzero(window.any(axis=1))
            if rows.size == 0:
                continue
            row = float(np.median(rows))
            global_y = y0 + row
            if entry.series == "temperature" and temp_calibrate is not None:
                value = temp_calibrate(global_y)
            else:
                value = maximum - (row / max(1, mask.shape[0] - 1)) * (maximum - minimum)
            points.append(
                TemperaturePoint(
                    series=entry.series,
                    value=round(float(value), 3),
                    unit=unit,
                    column_index=index,
                    pixel_x=round(float(column_x), 2),
                    pixel_y=round(float(global_y), 2),
                    timestamp=timestamps[index] if index < len(timestamps) else None,
                    timestamp_inferred=index in inferred_indices,
                )
            )
        coverage = len(points) / max(1, len(vertical))
        if coverage < 0.5:
            warnings.append(f"{entry.series} curve coverage is only {coverage:.0%}.")
        series_points[entry.series] = points

    blood_pressure: list[dict[str, Any]] = []
    for line in lines:
        match = re.search(r"(\d{2,3})\s*/\s*(\d{2,3})", line["text"])
        if not match:
            continue
        systolic, diastolic = int(match.group(1)), int(match.group(2))
        if not (70 <= systolic <= 250 and 30 <= diastolic <= 150):
            continue
        x_center = (line["bbox"][0] + line["bbox"][2]) / 2
        candidate_columns = [
            index
            for index, timestamp in enumerate(timestamps)
            if timestamp and index not in inferred_indices
        ]
        if not candidate_columns:
            candidate_columns = [index for index, timestamp in enumerate(timestamps) if timestamp]
        if not candidate_columns:
            column = int(np.argmin([abs(x_center - x) for x in vertical]))
        else:
            column = min(
                candidate_columns,
                key=lambda index: abs(x_center - vertical[index]),
            )
        blood_pressure.append(
            {
                "systolic": systolic,
                "diastolic": diastolic,
                "unit": "mmHg",
                "column_index": column,
                "timestamp": timestamps[column] if column < len(timestamps) else None,
                "source_text": line["text"],
                "bbox": line["bbox"],
            }
        )

    if not any(series_points.values()):
        raise QualityInsufficientError("No chart curves could be extracted.")
    total_points = sum(len(points) for points in series_points.values())
    quality = {
        "score": round(
            min(1.0, grid_info["confidence"]) * 0.4
            + min(1.0, total_points / max(1, len(vertical) * len(series_points))) * 0.6,
            3,
        ),
        "grid_confidence": grid_info["confidence"],
        "columns": len(vertical),
        "rows": len(horizontal),
        "points": total_points,
        "measurement_type": measurement_type,
        "missing_timestamps": sum(1 for value in timestamps if not value),
    }
    return TemperatureRecord(
        id=str(uuid.uuid4()),
        source_document_id=source_document_id,
        page_number=page_number,
        measurement_type=measurement_type,
        series=series_points,
        legend=legend,
        axis=axis_info,
        timestamps=timestamps,
        blood_pressure=blood_pressure,
        image_quality=quality,
        warnings=warnings,
        provenance=Provenance(
            source_page=page_number,
            algorithm=ALGORITHM_VERSION,
            algorithm_version=ALGORITHM_VERSION,
            parameters={
                "temperature_min_c": options.temperature_min_c,
                "temperature_max_c": options.temperature_max_c,
                "pulse_min_bpm": options.pulse_min_bpm,
                "pulse_max_bpm": options.pulse_max_bpm,
            },
        ),
    )
