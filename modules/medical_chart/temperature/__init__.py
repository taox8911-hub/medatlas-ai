"""Temperature / vital-sign chart analysis contracts.

The pure calibration helper is implemented and tested.  Chart layout analysis,
legend recognition and curve digitisation are not implemented; the entry point
raises instead of returning fabricated values.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from modules.common import ModuleNotImplementedError


class ChartCalibrationError(ValueError):
    pass


@dataclass
class AxisCalibration:
    pixel_min: float
    pixel_max: float
    value_min: float
    value_max: float
    axis_name: str = "temperature_c"
    method: str = "manual_two_point"
    confidence: float = 0.5

    def __post_init__(self) -> None:
        if self.pixel_max == self.pixel_min:
            raise ChartCalibrationError("Axis pixel positions must differ.")
        if self.value_max <= self.value_min:
            raise ChartCalibrationError("Axis maximum must be greater than minimum.")

    def value_at(self, pixel: float) -> float:
        ratio = (pixel - self.pixel_min) / (self.pixel_max - self.pixel_min)
        return self.value_min + ratio * (self.value_max - self.value_min)

    def pixel_at(self, value: float) -> float:
        ratio = (value - self.value_min) / (self.value_max - self.value_min)
        return self.pixel_min + ratio * (self.pixel_max - self.pixel_min)

    def to_dict(self) -> dict[str, Any]:
        return {
            "axis_name": self.axis_name,
            "pixel_min": self.pixel_min,
            "pixel_max": self.pixel_max,
            "value_min": self.value_min,
            "value_max": self.value_max,
            "units_per_pixel": (self.value_max - self.value_min)
            / (self.pixel_max - self.pixel_min),
            "method": self.method,
            "confidence": self.confidence,
        }


@dataclass
class TemperatureChartResult:
    measurement_type: str = "unknown"
    temperature_points: list[dict[str, Any]] = field(default_factory=list)
    pulse_points: list[dict[str, Any]] = field(default_factory=list)
    respiration_points: list[dict[str, Any]] = field(default_factory=list)
    blood_pressure_points: list[dict[str, Any]] = field(default_factory=list)
    pain_points: list[dict[str, Any]] = field(default_factory=list)
    provenance: dict[str, Any] = field(default_factory=dict)


def analyze_temperature_chart(*_args: Any, **_kwargs: Any) -> TemperatureChartResult:
    raise ModuleNotImplementedError(
        "Temperature chart layout parsing, legend/measurement-type recognition and "
        "curve digitisation are not implemented in this release. Axis calibration "
        "helpers are implemented and tested."
    )


MEASUREMENT_TYPES = ("axillary", "oral", "rectal", "tympanic", "unknown")
