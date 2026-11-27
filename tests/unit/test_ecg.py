from __future__ import annotations

import numpy as np
import pytest

from modules.medical_chart.ecg.calibration import (
    CalibrationError,
    GridCalibration,
    calibrate_from_grid_spacing,
)
from modules.medical_chart.ecg.signal import (
    SignalError,
    detect_r_peaks,
    digitize_trace,
    estimate_quality,
    filter_signal,
    remove_baseline,
    resample_signal,
)


def synthetic_ecg(
    heart_rate_bpm: float = 75.0, duration_s: float = 10.0, sampling_rate: float = 500.0
) -> np.ndarray:
    t = np.arange(0, duration_s, 1.0 / sampling_rate)
    period = 60.0 / heart_rate_bpm
    signal = 0.05 * np.sin(2 * np.pi * 0.3 * t)
    for beat in np.arange(0.3, duration_s, period):
        signal += 1.2 * np.exp(-((t - beat) ** 2) / (2 * 0.008**2))
        signal += 0.18 * np.exp(-((t - beat - 0.28) ** 2) / (2 * 0.04**2))
    return signal


def test_calibration_uses_physical_grid_and_never_guesses() -> None:
    calibration = GridCalibration(small_grid_px=4.0, paper_speed_mm_s=25.0, gain_mm_mv=10.0)
    assert calibration.seconds_per_pixel == pytest.approx(0.01)
    assert calibration.mv_per_pixel == pytest.approx(0.025)
    assert calibration.large_grid_px == pytest.approx(20.0)

    with pytest.raises(CalibrationError):
        GridCalibration(small_grid_px=0)
    with pytest.raises(CalibrationError):
        GridCalibration(small_grid_px=4, paper_speed_mm_s=0)
    with pytest.raises(CalibrationError):
        GridCalibration(small_grid_px=4, gain_mm_mv=0)


def test_calibration_confidence_reflects_measurement_quality() -> None:
    stable = calibrate_from_grid_spacing([4.0] * 12)
    unstable = calibrate_from_grid_spacing([4.0, 6.5])
    assert stable.confidence > unstable.confidence
    assert unstable.confidence <= 0.5
    assert stable.measured_large_grid_px == pytest.approx(20.0)


def test_digitize_trace_converts_pixels_to_physical_units() -> None:
    mask = np.zeros((100, 50), dtype=bool)
    mask[50, :] = True
    mask[50, 10] = False
    mask[40, 10] = True  # 10 px deflection upward (lower row => higher mV)
    times, values, quality = digitize_trace(
        mask, seconds_per_pixel=0.01, mv_per_pixel=0.025, baseline_row=50
    )
    assert len(times) == 50
    assert times[1] == pytest.approx(0.01)
    assert values[0] == pytest.approx(0.0)
    assert values[10] == pytest.approx(0.25)  # 10 px above baseline
    assert quality["coverage"] == 1.0
    assert quality["missing_columns"] == 0


def test_digitize_rejects_insufficient_coverage() -> None:
    mask = np.zeros((20, 100), dtype=bool)
    mask[:, :10] = True
    with pytest.raises(SignalError):
        digitize_trace(mask, seconds_per_pixel=0.01, mv_per_pixel=0.1, baseline_row=10)


def test_invalid_signal_inputs_fail_explicitly() -> None:
    with pytest.raises(SignalError):
        detect_r_peaks(np.zeros(10), sampling_rate=500)
    with pytest.raises(SignalError):
        filter_signal(np.zeros(100), sampling_rate=500)


def test_r_peak_detection_and_heart_rate() -> None:
    samples = synthetic_ecg(heart_rate_bpm=75.0, duration_s=12.0)
    result = detect_r_peaks(samples, sampling_rate=500)
    assert 10 <= len(result.peak_indices) <= 16
    assert result.heart_rate_bpm == pytest.approx(75.0, abs=4.0)
    assert all(0.7 < rr < 0.9 for rr in result.rr_intervals_s)
    assert result.algorithm == "scipy_find_peaks_v1"


def test_no_peaks_returns_no_fabricated_heart_rate() -> None:
    result = detect_r_peaks(np.zeros(5000), sampling_rate=500)
    assert result.peak_indices == []
    assert result.heart_rate_bpm is None


def test_filtering_and_baseline_removal_preserve_shape() -> None:
    samples = synthetic_ecg().astype(float)
    filtered, params = filter_signal(samples, 500.0)
    assert filtered.shape == samples.shape
    assert params["high_hz"] == 40.0
    assert params["notch_hz"] == 50.0
    baseline = remove_baseline(filtered, 500.0)
    assert baseline.shape == samples.shape
    quality = estimate_quality(baseline, 500.0, coverage=0.95)
    assert 0.0 <= quality["score"] <= 1.0
    assert "reasons" in quality


def test_resample_changes_rate_and_length() -> None:
    samples = np.sin(np.linspace(0, 10, 1000))
    resampled, rate = resample_signal(samples, 1000.0, 500.0)
    assert rate == 500.0
    assert len(resampled) == pytest.approx(500, abs=2)
