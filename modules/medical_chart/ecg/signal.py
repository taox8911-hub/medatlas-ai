"""ECG signal processing and measurement primitives.

Only algorithms implemented here are used by the backend.  Image-level lead
segmentation is a separate, not-yet-implemented stage; these functions operate
on a digitised trace once it exists and are covered by synthetic tests.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from scipy import signal as sp_signal


class SignalError(ValueError):
    pass


def digitize_trace(
    mask: np.ndarray,
    *,
    seconds_per_pixel: float,
    mv_per_pixel: float,
    baseline_row: float,
    x_offset: int = 0,
    min_coverage: float = 0.5,
) -> tuple[np.ndarray, np.ndarray, dict[str, Any]]:
    """Convert a binary trace mask into time/mV arrays.

    Each image column contributes the median row of trace pixels.  Empty
    columns are linearly interpolated; the missing-column ratio is returned so
    that callers can reject low-quality extractions instead of accepting them
    silently.
    """
    mask = np.asarray(mask, dtype=bool)
    if mask.ndim != 2 or mask.size == 0:
        raise SignalError("Trace mask must be a non-empty 2D array.")
    if seconds_per_pixel <= 0 or mv_per_pixel <= 0:
        raise SignalError("Calibration values must be positive.")

    height, width = mask.shape
    rows = np.full(width, np.nan, dtype=float)
    for column in range(width):
        pixels = np.flatnonzero(mask[:, column])
        if pixels.size:
            rows[column] = float(np.median(pixels))
    missing = int(np.isnan(rows).sum())
    coverage = 1.0 - missing / width
    if coverage < min_coverage:
        raise SignalError(
            f"Trace coverage is {coverage:.0%}, below the required {min_coverage:.0%}."
        )
    if missing:
        known = np.flatnonzero(~np.isnan(rows))
        if known.size == 0:
            raise SignalError("No trace pixels were found.")
        rows = np.interp(np.arange(width), known, rows[known])

    values = (baseline_row - rows) * mv_per_pixel
    times = (np.arange(width) + x_offset) * seconds_per_pixel
    quality = {
        "coverage": round(coverage, 4),
        "missing_columns": missing,
        "width_px": width,
        "height_px": height,
        "interpolated": missing > 0,
    }
    return times, values, quality


def resample_signal(
    samples: np.ndarray, original_rate: float, target_rate: float
) -> tuple[np.ndarray, float]:
    samples = np.asarray(samples, dtype=float)
    if original_rate <= 0 or target_rate <= 0:
        raise SignalError("Sampling rates must be positive.")
    if abs(original_rate - target_rate) < 1e-9:
        return samples, float(target_rate)
    from math import gcd

    source = int(round(original_rate))
    target = int(round(target_rate))
    divisor = gcd(source, target)
    resampled = sp_signal.resample_poly(samples, target // divisor, source // divisor)
    return resampled, float(target_rate)


def filter_signal(
    samples: np.ndarray,
    sampling_rate: float,
    *,
    low_hz: float = 0.5,
    high_hz: float = 40.0,
    notch_hz: float | None = 50.0,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Zero-phase band-pass plus optional mains notch.

    Parameters are returned with the processed signal; the original samples are
    never overwritten by the platform.
    """
    samples = np.asarray(samples, dtype=float)
    if samples.size < int(sampling_rate):
        raise SignalError("Signal is too short for the requested filter settings.")
    nyquist = sampling_rate / 2.0
    high = min(high_hz, nyquist * 0.95)
    if not 0 < low_hz < high:
        raise SignalError("Invalid band-pass range for this sampling rate.")
    sos = sp_signal.butter(4, [low_hz / nyquist, high / nyquist], btype="bandpass", output="sos")
    processed = sp_signal.sosfiltfilt(sos, samples)
    notch_applied = False
    if notch_hz and notch_hz < nyquist:
        b, a = sp_signal.iirnotch(notch_hz, 30.0, fs=sampling_rate)
        processed = sp_signal.filtfilt(b, a, processed)
        notch_applied = True
    return processed, {
        "low_hz": low_hz,
        "high_hz": high,
        "notch_hz": notch_hz if notch_applied else None,
        "sampling_rate": sampling_rate,
        "filter": "butterworth_order_4_zero_phase",
    }


def remove_baseline(samples: np.ndarray, sampling_rate: float) -> np.ndarray:
    samples = np.asarray(samples, dtype=float)
    if samples.size < 3:
        return samples.copy()
    window = max(3, int(sampling_rate * 0.6) | 1)
    if window >= samples.size:
        window = samples.size - 1 if samples.size % 2 == 0 else samples.size
    if window < 3:
        return samples - float(np.median(samples))
    return samples - sp_signal.medfilt(samples, kernel_size=window)


def estimate_quality(
    samples: np.ndarray, sampling_rate: float, *, coverage: float | None = None
) -> dict[str, Any]:
    samples = np.asarray(samples, dtype=float)
    if samples.size < 2:
        return {"score": 0.0, "reasons": ["signal too short"]}
    amplitude = float(np.percentile(samples, 95) - np.percentile(samples, 5))
    noise = float(np.std(np.diff(samples)) / np.sqrt(2.0))
    ratio = amplitude / (noise + 1e-9)
    score = float(np.clip(ratio / 30.0, 0.0, 1.0))
    reasons: list[str] = []
    if coverage is not None and coverage < 0.8:
        score *= coverage
        reasons.append(f"trace coverage {coverage:.0%}")
    if noise > 0.25:
        reasons.append("high sample-to-sample noise")
    if amplitude < 0.05:
        reasons.append("low amplitude")
    return {
        "score": round(score, 3),
        "amplitude_mv_p95_p5": round(amplitude, 4),
        "noise_estimate_mv": round(noise, 4),
        "coverage": coverage,
        "reasons": reasons,
    }


@dataclass
class RPeakResult:
    peak_indices: list[int]
    peak_times_s: list[float]
    rr_intervals_s: list[float]
    heart_rate_bpm: float | None
    heart_rate_variability_sdnn_ms: float | None
    algorithm: str = "scipy_find_peaks_v1"
    parameters: dict[str, Any] = field(default_factory=dict)


def detect_r_peaks(
    samples: np.ndarray,
    sampling_rate: float,
    *,
    min_bpm: float = 30.0,
    max_bpm: float = 240.0,
    adaptive_prominence: bool = True,
) -> RPeakResult:
    """Detect R peaks in a processed, positive-R ECG lead."""
    samples = np.asarray(samples, dtype=float)
    if sampling_rate <= 0:
        raise SignalError("Sampling rate must be positive.")
    if samples.size < sampling_rate:
        raise SignalError("At least one second of signal is required for R-peak detection.")
    if max_bpm <= min_bpm:
        raise SignalError("max_bpm must be greater than min_bpm.")

    distance = max(1, int(sampling_rate * 60.0 / max_bpm))
    center = float(np.median(samples))
    spread = float(np.percentile(samples, 99) - center)
    if spread <= 0:
        spread = float(np.max(samples) - np.min(samples))
    if adaptive_prominence:
        prominence = max(0.1, 0.25 * spread)
        height = center + 0.45 * spread
    else:
        prominence = 0.05
        height = center
    peaks, properties = sp_signal.find_peaks(
        samples, distance=distance, prominence=prominence, height=height
    )
    fallback_used = False
    if peaks.size == 0 and adaptive_prominence:
        # Retry with relaxed thresholds, but report that a fallback was used.
        fallback_used = True
        prominence = max(0.05, 0.1 * spread)
        height = center + 0.2 * spread
        peaks, properties = sp_signal.find_peaks(
            samples, distance=distance, prominence=prominence, height=height
        )
    if peaks.size == 0:
        return RPeakResult(
            peak_indices=[],
            peak_times_s=[],
            rr_intervals_s=[],
            heart_rate_bpm=None,
            heart_rate_variability_sdnn_ms=None,
            parameters={
                "distance_samples": distance,
                "prominence_mv": round(prominence, 4),
                "height_mv": round(height, 4),
                "fallback_used": fallback_used,
                "note": "no peaks passed the detection thresholds",
            },
        )

    peak_times = (peaks / sampling_rate).tolist()
    rr = np.diff(peaks) / sampling_rate
    rr = rr[(rr > 60.0 / max_bpm) & (rr < 60.0 / min_bpm)]
    heart_rate = 60.0 / float(np.median(rr)) if rr.size else None
    sdnn = float(np.std(rr) * 1000.0) if rr.size > 1 else None
    return RPeakResult(
        peak_indices=peaks.astype(int).tolist(),
        peak_times_s=[round(t, 6) for t in peak_times],
        rr_intervals_s=[round(float(v), 6) for v in rr.tolist()],
        heart_rate_bpm=round(heart_rate, 2) if heart_rate else None,
        heart_rate_variability_sdnn_ms=round(sdnn, 2) if sdnn is not None else None,
        parameters={
            "distance_samples": distance,
            "prominence_mv": round(prominence, 4),
            "height_mv": round(height, 4),
            "fallback_used": fallback_used,
            "prominences": [round(float(v), 4) for v in properties.get("prominences", [])],
        },
    )
