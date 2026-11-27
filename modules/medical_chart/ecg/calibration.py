"""ECG grid calibration.

Calibration values are always explicit and stored with a confidence.  The
platform never guesses paper speed or gain from image dimensions alone.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import median, pstdev
from typing import Any


class CalibrationError(ValueError):
    pass


@dataclass
class GridCalibration:
    small_grid_px: float
    paper_speed_mm_s: float = 25.0
    gain_mm_mv: float = 10.0
    method: str = "manual"
    confidence: float = 0.5
    measured_large_grid_px: float | None = None
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not 1.0 <= self.small_grid_px <= 200.0:
            raise CalibrationError("small_grid_px must be between 1 and 200 pixels.")
        if not 1.0 <= self.paper_speed_mm_s <= 100.0:
            raise CalibrationError("paper_speed_mm_s must be between 1 and 100 mm/s.")
        if not 1.0 <= self.gain_mm_mv <= 100.0:
            raise CalibrationError("gain_mm_mv must be between 1 and 100 mm/mV.")
        if not 0.0 <= self.confidence <= 1.0:
            raise CalibrationError("confidence must be within [0, 1].")

    @property
    def large_grid_px(self) -> float:
        # Standard ECG paper: one large square = 5 small squares (5 mm).
        return self.small_grid_px * 5.0

    @property
    def seconds_per_pixel(self) -> float:
        # 1 small square = 1 mm = 1/paper_speed seconds.
        return 1.0 / (self.paper_speed_mm_s * self.small_grid_px)

    @property
    def mv_per_pixel(self) -> float:
        # 1 small square = 1 mm = 1/gain mV.
        return 1.0 / (self.gain_mm_mv * self.small_grid_px)

    def to_dict(self) -> dict[str, Any]:
        return {
            "small_grid_px": self.small_grid_px,
            "large_grid_px": self.large_grid_px,
            "paper_speed_mm_s": self.paper_speed_mm_s,
            "gain_mm_mv": self.gain_mm_mv,
            "seconds_per_pixel": self.seconds_per_pixel,
            "mv_per_pixel": self.mv_per_pixel,
            "method": self.method,
            "confidence": self.confidence,
            "measured_large_grid_px": self.measured_large_grid_px,
            "extra": self.extra,
        }


def calibrate_from_grid_spacing(
    spacing_px: list[float],
    *,
    paper_speed_mm_s: float = 25.0,
    gain_mm_mv: float = 10.0,
    method: str = "grid_autocorrelation",
) -> GridCalibration:
    """Build a calibration from measured small-square widths.

    Confidence combines measurement consistency (coefficient of variation) and
    sample size.  Fewer than three measurements cannot exceed 0.5 confidence.
    """
    values = [float(v) for v in spacing_px if float(v) > 0]
    if not values:
        raise CalibrationError("At least one positive grid spacing measurement is required.")
    spacing = median(values)
    if len(values) >= 2:
        cv = pstdev(values) / spacing
    else:
        cv = 0.5
    consistency = max(0.0, 1.0 - min(cv, 1.0))
    sample_factor = min(1.0, len(values) / 10.0)
    confidence = round(max(0.1, min(0.95, 0.55 * consistency + 0.4 * sample_factor)), 3)
    if len(values) < 3:
        confidence = min(confidence, 0.5)
    return GridCalibration(
        small_grid_px=spacing,
        paper_speed_mm_s=paper_speed_mm_s,
        gain_mm_mv=gain_mm_mv,
        method=method,
        confidence=confidence,
        measured_large_grid_px=spacing * 5.0,
        extra={"measurements": values},
    )
