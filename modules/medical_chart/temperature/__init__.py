"""Temperature / vital-sign chart analysis.

The image pipeline, calibration helpers and data contracts are implemented. See
``pipeline.analyze_temperature_chart`` for the supported structured charts and
their limitations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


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
class TemperaturePoint:
    series: str
    value: float
    unit: str
    column_index: int
    pixel_x: float
    pixel_y: float
    timestamp: str | None = None
    timestamp_inferred: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "series": self.series,
            "value": self.value,
            "unit": self.unit,
            "column_index": self.column_index,
            "pixel_x": self.pixel_x,
            "pixel_y": self.pixel_y,
            "timestamp": self.timestamp,
            "timestamp_inferred": self.timestamp_inferred,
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


def analyze_temperature_chart(
    image_bytes: bytes,
    *,
    source_document_id: str,
    page_number: int = 1,
    options: Any = None,
    ocr_engine: Any = None,
) -> Any:
    from modules.medical_chart.temperature.pipeline import (
        analyze_temperature_chart as _analyze,
    )

    return _analyze(
        image_bytes,
        source_document_id=source_document_id,
        page_number=page_number,
        options=options,
        ocr_engine=ocr_engine,
    )


MEASUREMENT_TYPES = ("axillary", "oral", "rectal", "tympanic", "unknown")
