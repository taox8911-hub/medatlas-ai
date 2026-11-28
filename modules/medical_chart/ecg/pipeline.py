"""ECG image →?digital signal pipeline.

The pipeline is deliberately staged and traceable:

1. decode + quality metrics
2. optional paper quad detection / perspective correction
3. grid colour mask and spacing measurement
4. calibration from explicit values or printed metadata (never guessed silently)
5. lead-label OCR plus standard 3×4 layout inference for ambiguous labels
6. per-lead trace extraction, gap handling and quality reporting
7. resampling, filtering, R-peak/RR/heart-rate measurement
8. ECGRecord with provenance

It is validated on synthetic ECG images and controlled scans. It does not claim
clinical-grade accuracy on arbitrary phone photos.
"""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass, field
from importlib.metadata import PackageNotFoundError, version
from typing import Any

import cv2
import numpy as np
from scipy import signal as sp_signal

from modules.common import (
    EngineUnavailableError,
    MedAtlasModuleError,
    Provenance,
    QualityInsufficientError,
)
from modules.medical_chart.ecg import (
    CLINICAL_DISCLAIMER,
    ECGLead,
    ECGMeasurements,
    ECGRecord,
)
from modules.medical_chart.ecg.calibration import calibrate_from_grid_spacing
from modules.medical_chart.ecg.signal import (
    detect_r_peaks,
    estimate_quality,
    filter_signal,
    resample_signal,
)
from modules.ocr.engines import OCREngine

try:
    PDFIUM_VERSION = version("pypdfium2")
except PackageNotFoundError:  # pragma: no cover
    PDFIUM_VERSION = None

ALGORITHM_VERSION = "ecg_image_pipeline_v1"
TARGET_SAMPLING_RATE = 500.0
STANDARD_LAYOUT = [
    ["I", "aVR", "V1", "V4"],
    ["II", "aVL", "V2", "V5"],
    ["III", "aVF", "V3", "V6"],
]
CELL_BY_LEAD = {
    name: (row, col) for row, names in enumerate(STANDARD_LAYOUT) for col, name in enumerate(names)
}
LEAD_NAME_MAP = {
    "I": "I",
    "II": "II",
    "III": "III",
    "AVR": "aVR",
    "AVL": "aVL",
    "AVF": "aVF",
    **{f"V{i}": f"V{i}" for i in range(1, 7)},
}


@dataclass
class LeadRegion:
    name: str
    bbox: list[float]
    label_confidence: float
    inferred: bool
    source_region: dict[str, Any] = field(default_factory=dict)


@dataclass
class GridDetection:
    small_grid_px: float
    row_px: float | None
    col_px: float | None
    confidence: float
    method: str
    issues: list[str] = field(default_factory=list)


@dataclass
class ECGAnalysisOptions:
    paper_speed_mm_s: float | None = None
    gain_mm_mv: float | None = None
    small_grid_px: float | None = None
    require_grid: bool = True
    allow_uncorrected: bool = True
    max_leads: int = 12


def _decode(image_bytes: bytes) -> np.ndarray:
    buffer = np.frombuffer(image_bytes, dtype=np.uint8)
    image = cv2.imdecode(buffer, cv2.IMREAD_COLOR)
    if image is None:
        raise QualityInsufficientError("ECG image could not be decoded.")
    return image


def _order_quad(points: np.ndarray) -> np.ndarray:
    points = points.reshape(4, 2).astype(np.float32)
    ordered = np.zeros((4, 2), dtype=np.float32)
    sums = points.sum(axis=1)
    diffs = np.diff(points, axis=1).reshape(-1)
    ordered[0] = points[np.argmin(sums)]
    ordered[2] = points[np.argmax(sums)]
    ordered[1] = points[np.argmin(diffs)]
    ordered[3] = points[np.argmax(diffs)]
    return ordered


def _correct_perspective(image: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
    """Detect a light paper sheet on a darker background and rectify it.

    A full-frame scan is treated as already rectified. When no reliable paper
    boundary exists the original image is returned with a warning; the caller
    can decide whether to reject it.
    """
    height, width = image.shape[:2]
    scale = min(1.0, 1200.0 / max(height, width))
    small = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (7, 7), 0)
    _, binary = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return image, {
            "method": "none",
            "confidence": 0.0,
            "issue": "No paper boundary contour was found.",
        }
    contour = max(contours, key=cv2.contourArea)
    area = float(cv2.contourArea(contour))
    frame_area = float(small.shape[0] * small.shape[1])
    if area < 0.35 * frame_area:
        return image, {
            "method": "none",
            "confidence": 0.0,
            "issue": "Paper boundary covers too little of the image.",
        }
    perimeter = cv2.arcLength(contour, True)
    approx = cv2.approxPolyDP(contour, 0.02 * perimeter, True)
    if len(approx) != 4:
        return image, {
            "method": "none",
            "confidence": 0.0,
            "issue": "Paper boundary is not a four-corner quadrilateral.",
        }
    quad = _order_quad(approx / scale)
    margin = 4.0
    touches_border = (
        np.min(quad[:, 0]) <= margin
        and np.min(quad[:, 1]) <= margin
        and np.max(quad[:, 0]) >= width - margin
        and np.max(quad[:, 1]) >= height - margin
    )
    if touches_border:
        return image, {
            "method": "full_frame",
            "confidence": 0.95,
            "quad": quad.round(1).tolist(),
            "issue": None,
        }
    top_left, top_right, bottom_right, bottom_left = quad
    rect_width = int(
        max(np.linalg.norm(bottom_right - bottom_left), np.linalg.norm(top_right - top_left))
    )
    rect_height = int(
        max(np.linalg.norm(top_right - bottom_right), np.linalg.norm(top_left - bottom_left))
    )
    if rect_width < 200 or rect_height < 200:
        return image, {
            "method": "none",
            "confidence": 0.0,
            "issue": "Detected paper rectangle is too small.",
        }
    destination = np.array(
        [[0, 0], [rect_width - 1, 0], [rect_width - 1, rect_height - 1], [0, rect_height - 1]],
        dtype=np.float32,
    )
    matrix = cv2.getPerspectiveTransform(quad, destination)
    corrected = cv2.warpPerspective(image, matrix, (rect_width, rect_height))
    return corrected, {
        "method": "paper_contour",
        "confidence": round(min(0.98, 0.6 + area / frame_area * 0.4), 3),
        "quad": quad.round(1).tolist(),
        "issue": None,
    }


def _grid_mask(image: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    hue, saturation, value = cv2.split(hsv)
    red = ((hue <= 12) | (hue >= 168)) & (saturation >= 35) & (value >= 110)
    # Light pink grid can be low-saturation; keep bright reddish pixels too.
    pinkish = (
        (image[:, :, 2].astype(np.int16) - image[:, :, 1].astype(np.int16) > 12)
        & (image[:, :, 2].astype(np.int16) - image[:, :, 0].astype(np.int16) > 12)
        & (value >= 120)
    )
    return ((red | pinkish).astype(np.uint8)) * 255


def _spacing_from_profile(profile: np.ndarray) -> tuple[float | None, float, list[str]]:
    profile = profile.astype(float)
    if profile.size < 20 or profile.max() <= 0:
        return None, 0.0, ["Grid projection is empty."]
    smoothed = sp_signal.savgol_filter(profile, 11, 2) if profile.size > 12 else profile
    peaks, _ = sp_signal.find_peaks(
        smoothed, distance=3, prominence=max(0.5, smoothed.max() * 0.08)
    )
    if peaks.size < 6:
        return None, 0.0, ["Too few grid line peaks."]
    diffs = np.diff(peaks).astype(float)
    plausible = diffs[(diffs >= 3) & (diffs <= 40)]
    if plausible.size < 5:
        return None, 0.0, ["Grid spacing is outside the plausible pixel range."]
    median = float(np.median(plausible))
    consistent = plausible[(plausible >= median * 0.75) & (plausible <= median * 1.25)]
    if consistent.size < 4:
        return None, 0.0, ["Grid line spacing is inconsistent."]
    spacing = float(np.median(consistent))
    cv = float(np.std(consistent) / spacing) if spacing else 1.0
    confidence = max(0.0, min(1.0, 0.95 - cv * 2.0)) * min(1.0, consistent.size / 12.0)
    issues: list[str] = []
    if confidence < 0.35:
        issues.append(f"Low grid confidence ({confidence:.2f}).")
    return spacing, round(confidence, 3), issues


def detect_grid(image: np.ndarray) -> GridDetection:
    mask = _grid_mask(image)
    pixel_ratio = float(np.count_nonzero(mask)) / max(1, mask.size)
    if pixel_ratio < 0.002:
        return GridDetection(0, None, None, 0.0, "none", ["No coloured grid detected."])
    col_spacing, col_conf, col_issues = _spacing_from_profile(mask.sum(axis=0))
    row_spacing, row_conf, row_issues = _spacing_from_profile(mask.sum(axis=1))
    issues = col_issues + row_issues
    candidates = [
        (spacing, conf, name)
        for spacing, conf, name in (
            (col_spacing, col_conf, "columns"),
            (row_spacing, row_conf, "rows"),
        )
        if spacing is not None
    ]
    if not candidates:
        return GridDetection(0, row_spacing, col_spacing, 0.0, "none", issues)
    spacing, confidence, source = max(candidates, key=lambda item: item[1])
    if (
        col_spacing
        and row_spacing
        and min(col_spacing, row_spacing) / max(col_spacing, row_spacing) < 0.85
    ):
        issues.append(
            f"Horizontal/vertical grid spacing differ ({col_spacing:.2f}px vs {row_spacing:.2f}px)."
        )
    return GridDetection(
        small_grid_px=round(spacing, 3),
        row_px=round(row_spacing, 3) if row_spacing else None,
        col_px=round(col_spacing, 3) if col_spacing else None,
        confidence=confidence,
        method=f"colour_projection_{source}",
        issues=issues,
    )


def parse_calibration_text(text: str) -> tuple[float | None, float | None]:
    speed_match = re.search(r"(\d{1,3})\s*mm\s*/\s*s", text, re.IGNORECASE)
    gain_match = re.search(r"(\d{1,2}(?:\.\d+)?)\s*mm\s*/\s*mV", text, re.IGNORECASE)
    speed = float(speed_match.group(1)) if speed_match else None
    gain = float(gain_match.group(1)) if gain_match else None
    return speed, gain


def _normalise_label(text: str) -> str | None:
    compact = re.sub(r"[^A-Za-z0-9]", "", text).upper()
    if compact in LEAD_NAME_MAP:
        return LEAD_NAME_MAP[compact]
    return None


def _extract_labels(
    engine: OCREngine, image: np.ndarray
) -> tuple[dict[str, dict[str, Any]], list[str], str]:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    text_image = np.full_like(gray, 255)
    text_image[gray < 110] = 0
    encoded, png = cv2.imencode(".png", text_image)
    if not encoded:
        raise MedAtlasModuleError("Could not encode ECG image for label OCR.")
    lines = engine.extract(png.tobytes())
    labels: dict[str, dict[str, Any]] = {}
    raw_texts: list[str] = []
    for line in lines:
        name = _normalise_label(line.text)
        if name is None:
            continue
        raw_texts.append(line.text)
        candidate = {
            "text": line.text,
            "confidence": line.confidence or 0.0,
            "bbox": line.bbox,
        }
        existing = labels.get(name)
        if existing is None or candidate["confidence"] > existing["confidence"]:
            labels[name] = candidate
    return labels, raw_texts, "rapidocr_labels"


def _standard_layout_regions(
    labels: dict[str, dict[str, Any]], width: int, height: int
) -> tuple[list[LeadRegion], dict[str, Any], list[str]]:
    """Fill missing labels using the common 3×4 layout, anchored to OCR labels."""
    issues: list[str] = []
    anchors: dict[tuple[int, int], dict[str, Any]] = {}
    for name, item in labels.items():
        cell = CELL_BY_LEAD.get(name)
        if cell is None:
            continue
        anchors[cell] = item
    if len(anchors) < 7:
        raise QualityInsufficientError(
            "ECG lead labels could not be reliably recognised. "
            f"Recognised: {sorted(labels)}. Provide clearer labels or manual regions."
        )
    rows = sorted({row for row, _ in anchors})
    cols = sorted({col for _, col in anchors})
    if len(rows) < 2 or len(cols) < 2:
        raise QualityInsufficientError("Lead label positions do not form a usable 3×4 layout.")
    heights = [item["bbox"][3] - item["bbox"][1] for item in anchors.values()]
    label_height = float(np.median(heights))
    col_x = {
        col: float(np.median([item["bbox"][0] for (row, c), item in anchors.items() if c == col]))
        for col in cols
    }
    row_y = {
        row: float(np.median([item["bbox"][1] for (r, col), item in anchors.items() if r == row]))
        for row in rows
    }
    spacings = np.diff(sorted(col_x.values())).tolist()
    if spacings:
        estimated_col_spacing = float(np.median(spacings))
    else:
        estimated_col_spacing = width / 4.0
    for col in range(4):
        if col not in col_x:
            if col - 1 in col_x and col - 2 in col_x:
                col_x[col] = 2 * col_x[col - 1] - col_x[col - 2]
            elif col + 1 in col_x:
                col_x[col] = col_x[col + 1] - estimated_col_spacing
            elif col - 1 in col_x:
                col_x[col] = col_x[col - 1] + estimated_col_spacing
            else:
                col_x[col] = estimated_col_spacing * col
            issues.append(f"Column {col + 1} label missing; position inferred from layout.")
    for row in range(3):
        if row not in row_y:
            if row_y:
                spacing = (
                    float(np.median(np.diff(sorted(row_y.values()))))
                    if len(row_y) > 1
                    else height / 3
                )
                row_y[row] = max(row_y) + spacing if row > max(row_y) else min(row_y) - spacing
            else:
                row_y[row] = height / 3 * row
            issues.append(f"Row {row + 1} label missing; position inferred from layout.")
    for col in range(4):
        if col not in cols and col != 0:
            issues.append(f"Column {col + 1} had no direct label anchor.")
    regions: list[LeadRegion] = []
    for row in range(3):
        for col in range(4):
            name = STANDARD_LAYOUT[row][col]
            direct = anchors.get((row, col))
            x0 = max(2.0, col_x.get(col, 2.0))
            x1 = col_x.get(col + 1, width - 2) - 12 if col < 3 else width - 12
            y0 = row_y[row] + label_height * 1.6
            y1 = row_y.get(row + 1, height) - 12
            if x1 <= x0 + 50 or y1 <= y0 + 50:
                issues.append(f"Lead {name} region is too small; skipped.")
                continue
            if direct:
                confidence = float(direct["confidence"])
                inferred = False
            else:
                confidence = 0.45
                inferred = True
                issues.append(f"Lead {name} label was not read; assigned by standard 3×4 layout.")
            regions.append(
                LeadRegion(
                    name=name,
                    bbox=[x0, y0, x1, y1],
                    label_confidence=round(confidence, 3),
                    inferred=inferred,
                    source_region={
                        "label_bbox": direct["bbox"] if direct else None,
                        "label_text": direct["text"] if direct else None,
                        "method": "ocr_label" if direct else "standard_layout_inference",
                    },
                )
            )
    method = "ocr_labels_with_layout_fill" if any(r.inferred for r in regions) else "ocr_labels"
    return regions, {"method": method, "label_height": label_height}, issues


def _extract_trace(region: np.ndarray) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
    # The trace is dark; the grid is pink/light. Ignore very light pixels.
    mask = gray < 105
    if np.count_nonzero(mask) < 20:
        raise QualityInsufficientError("No dark trace pixels were found in the lead region.")
    height, width = mask.shape
    found_rows, _ = np.nonzero(mask)
    baseline_initial = float(np.median(found_rows)) if found_rows.size else height / 2.0
    rows = np.full(width, np.nan)
    for x in range(width):
        candidates = np.flatnonzero(mask[:, x])
        if candidates.size:
            rows[x] = float(candidates[np.argmax(np.abs(candidates - baseline_initial))])
    coverage = float(np.count_nonzero(~np.isnan(rows)) / width)
    if coverage < 0.35:
        raise QualityInsufficientError(
            f"Trace coverage is only {coverage:.0%}; the lead was rejected."
        )
    missing_before = int(np.isnan(rows).sum())
    if missing_before:
        known = np.flatnonzero(~np.isnan(rows))
        rows = np.interp(np.arange(width), known, rows[known])
    longest_gap = 0
    current_gap = 0
    for value in rows:
        if math.isnan(value):
            current_gap += 1
            longest_gap = max(longest_gap, current_gap)
        else:
            current_gap = 0
    baseline = float(np.median(rows))
    return (
        rows,
        np.array([baseline, coverage, longest_gap]),
        {
            "coverage": round(coverage, 4),
            "baseline_y": round(baseline, 2),
            "missing_columns_interpolated": missing_before,
            "longest_gap_px": longest_gap,
            "threshold_gray": 105,
        },
    )


def _quality_score(image: np.ndarray, trace_quality: dict[str, Any]) -> dict[str, Any]:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    contrast = float(np.percentile(gray, 95) - np.percentile(gray, 5))
    coverage = float(trace_quality.get("coverage", 0))
    score = min(1.0, blur / 200.0) * 0.3 + min(1.0, contrast / 180.0) * 0.2 + coverage * 0.5
    issues = []
    if blur < 30:
        issues.append("Image appears blurry.")
    if contrast < 50:
        issues.append("Low image contrast.")
    if coverage < 0.8:
        issues.append("Trace coverage is incomplete.")
    return {
        "score": round(score, 3),
        "blur_variance": round(blur, 2),
        "contrast_p95_p5": round(contrast, 2),
        "trace_coverage": round(coverage, 4),
        "issues": issues,
    }


def analyze_ecg_image(
    image_bytes: bytes,
    *,
    source_document_id: str,
    page_number: int = 1,
    options: ECGAnalysisOptions | None = None,
    ocr_engine: OCREngine | None = None,
) -> ECGRecord:
    options = options or ECGAnalysisOptions()
    image = _decode(image_bytes)
    original_shape = image.shape[:2]
    image, perspective = _correct_perspective(image)
    if perspective.get("issue"):
        if not options.allow_uncorrected:
            raise QualityInsufficientError(
                "Paper boundary could not be reliably detected: " + str(perspective["issue"])
            )
    grid = detect_grid(image)
    if options.small_grid_px is not None:
        small_grid_px = options.small_grid_px
        grid_confidence = max(grid.confidence, 0.9)
        grid_method = "manual_small_grid"
        grid_issues = grid.issues
    else:
        small_grid_px = grid.small_grid_px
        grid_confidence = grid.confidence
        grid_method = grid.method
        grid_issues = grid.issues
        if not small_grid_px or grid_confidence < 0.3:
            raise QualityInsufficientError(
                "ECG grid spacing could not be measured reliably. "
                "Provide small_grid_px or a clearer image."
            )

    if ocr_engine is None:
        try:
            from modules.ocr.engines import create_engine

            ocr_engine = create_engine("rapidocr", "auto")
        except Exception as exc:
            raise EngineUnavailableError(f"Lead label OCR engine is unavailable: {exc}") from exc
    labels, raw_labels, label_method = _extract_labels(ocr_engine, image)
    if not labels:
        raise QualityInsufficientError(
            "No lead labels were recognised. ECG lead segmentation cannot be trusted."
        )
    label_text = " ".join(raw_labels)
    parsed_speed, parsed_gain = parse_calibration_text(label_text)
    paper_speed = options.paper_speed_mm_s or parsed_speed
    gain = options.gain_mm_mv or parsed_gain
    if paper_speed is None or gain is None:
        raise QualityInsufficientError(
            "Paper speed and gain could not be confirmed. Provide paper_speed_mm_s and "
            "gain_mm_mv explicitly, or use an image with printed calibration metadata."
        )
    calibration = calibrate_from_grid_spacing(
        [small_grid_px] * 3,
        paper_speed_mm_s=paper_speed,
        gain_mm_mv=gain,
        method=(
            "explicit_plus_grid"
            if options.small_grid_px is not None
            else "printed_metadata_plus_grid"
            if parsed_speed and parsed_gain
            else "explicit_calibration_plus_grid"
        ),
    )
    calibration.confidence = round(
        min(0.95, 0.5 * calibration.confidence + 0.5 * grid_confidence), 3
    )

    regions, layout_info, layout_issues = _standard_layout_regions(
        labels, image.shape[1], image.shape[0]
    )
    warnings = list(
        perspective.get("issues", []) if isinstance(perspective.get("issues"), list) else []
    )
    warnings.extend(grid_issues)
    warnings.extend(layout_issues)
    leads: list[ECGLead] = []
    for region in regions:
        x0, y0, x1, y1 = (int(round(v)) for v in region.bbox)
        x0 = max(0, min(x0, image.shape[1] - 2))
        x1 = max(x0 + 1, min(x1, image.shape[1]))
        y0 = max(0, min(y0, image.shape[0] - 2))
        y1 = max(y0 + 1, min(y1, image.shape[0]))
        crop = image[y0:y1, x0:x1]
        try:
            rows, stats, trace_quality = _extract_trace(crop)
        except QualityInsufficientError as exc:
            warnings.append(f"Lead {region.name} skipped: {exc}")
            continue
        baseline = float(stats[0])
        seconds_per_pixel = calibration.seconds_per_pixel
        mv_per_pixel = calibration.mv_per_pixel
        raw = (baseline - rows) * mv_per_pixel
        native_rate = 1.0 / seconds_per_pixel
        try:
            processed, rate = resample_signal(raw, native_rate, TARGET_SAMPLING_RATE)
            filtered, filter_params = filter_signal(processed, rate)
            processing = {
                "filter": filter_params,
                "resampled_from_hz": round(native_rate, 3),
                "sampling_rate_hz": rate,
            }
        except Exception as exc:
            warnings.append(f"Lead {region.name} filtering failed: {exc}")
            filtered = raw - float(np.median(raw))
            rate = native_rate
            processing = {"filter": None, "error": str(exc)}
        quality = estimate_quality(filtered, rate, coverage=float(stats[1]))
        quality.update(trace_quality)
        quality["label_confidence"] = region.label_confidence
        quality["label_inferred"] = region.inferred
        leads.append(
            ECGLead(
                lead_name=region.name,
                samples_mv=[round(float(v), 5) for v in filtered.tolist()],
                raw_samples_mv=[round(float(v), 5) for v in raw.tolist()],
                sampling_rate=float(rate),
                time_start_s=0.0,
                source_region={
                    "bbox": [float(x0), float(y0), float(x1), float(y1)],
                    "page_number": page_number,
                    "label": region.source_region,
                },
                quality=quality,
                processing=processing,
            )
        )

    if len(leads) < 8:
        raise QualityInsufficientError(
            f"Only {len(leads)} leads could be digitised; at least 8 are required for a useful record."
        )
    measurements = ECGMeasurements()
    measurement_lead = next((lead for lead in leads if lead.lead_name == "II"), leads[0])
    try:
        peak_result = detect_r_peaks(
            np.asarray(measurement_lead.samples_mv), measurement_lead.sampling_rate
        )
        measurements = ECGMeasurements(
            rr_intervals_s=peak_result.rr_intervals_s,
            heart_rate_bpm=peak_result.heart_rate_bpm,
            r_peaks_s=peak_result.peak_times_s,
            heart_rate_variability_sdnn_ms=peak_result.heart_rate_variability_sdnn_ms,
            algorithm=peak_result.algorithm,
            parameters=peak_result.parameters,
            lead_name=measurement_lead.lead_name,
        )
    except Exception as exc:
        warnings.append(f"R-peak measurement failed: {exc}")
    image_quality = _quality_score(
        image,
        {"coverage": np.mean([lead.quality.get("coverage", 0) for lead in leads]) if leads else 0},
    )
    record = ECGRecord(
        id=str(uuid.uuid4()),
        source_document_id=source_document_id,
        image_quality=image_quality,
        calibration=calibration.to_dict(),
        paper_speed_mm_s=paper_speed,
        gain_mm_mv=gain,
        leads=leads,
        measurements=measurements,
        processing_metadata={
            "algorithm": ALGORITHM_VERSION,
            "page_number": page_number,
            "original_shape": [int(original_shape[1]), int(original_shape[0])],
            "corrected_shape": [int(image.shape[1]), int(image.shape[0])],
            "perspective": perspective,
            "grid": {
                "small_grid_px": small_grid_px,
                "confidence": grid_confidence,
                "method": grid_method,
                "row_px": grid.row_px,
                "col_px": grid.col_px,
            },
            "labels": {
                "method": label_method,
                "recognised": sorted(labels),
                "raw": raw_labels,
            },
            "layout": layout_info,
            "warnings": warnings,
            "ocr_heart_rate_bpm": _parse_reported_heart_rate(label_text),
            "pdfium_version": PDFIUM_VERSION,
            "disclaimer": CLINICAL_DISCLAIMER,
        },
        provenance=Provenance(
            source_page=page_number,
            engine="rapidocr",
            algorithm=ALGORITHM_VERSION,
            algorithm_version=ALGORITHM_VERSION,
            parameters={
                "paper_speed_mm_s": paper_speed,
                "gain_mm_mv": gain,
                "small_grid_px": small_grid_px,
            },
        ),
    )
    return record


def _parse_reported_heart_rate(text: str) -> float | None:
    match = re.search(
        r"(?:HR|\u5fc3\u7387|Heart\s*Rate)\s*[:\uff1a]?\s*(\d{2,3})", text, re.IGNORECASE
    )
    return float(match.group(1)) if match else None
