"""ECG data contracts shared by the API, workers and exporters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from modules.common import ModuleNotImplementedError, Provenance


@dataclass
class ECGLead:
    lead_name: str
    samples_mv: list[float]
    sampling_rate: float
    amplitude_unit: str = "mV"
    time_unit: str = "s"
    time_start_s: float = 0.0
    source_region: dict[str, Any] = field(default_factory=dict)
    quality: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "lead": self.lead_name,
            "samples": self.samples_mv,
            "sampling_rate": self.sampling_rate,
            "amplitude_unit": self.amplitude_unit,
            "time_unit": self.time_unit,
            "time_start_s": self.time_start_s,
            "source_region": self.source_region,
            "quality": self.quality,
        }


@dataclass
class ECGMeasurements:
    rr_intervals_s: list[float] = field(default_factory=list)
    heart_rate_bpm: float | None = None
    r_peaks_s: list[float] = field(default_factory=list)
    heart_rate_variability_sdnn_ms: float | None = None
    algorithm: str = "scipy_find_peaks_v1"

    def to_dict(self) -> dict[str, Any]:
        return {
            "rr_intervals_s": self.rr_intervals_s,
            "heart_rate_bpm": self.heart_rate_bpm,
            "r_peaks_s": self.r_peaks_s,
            "heart_rate_variability_sdnn_ms": self.heart_rate_variability_sdnn_ms,
            "algorithm": self.algorithm,
        }


@dataclass
class ECGRecord:
    id: str
    source_document_id: str
    image_quality: dict[str, Any] = field(default_factory=dict)
    calibration: dict[str, Any] = field(default_factory=dict)
    paper_speed_mm_s: float | None = None
    gain_mm_mv: float | None = None
    leads: list[ECGLead] = field(default_factory=list)
    measurements: ECGMeasurements = field(default_factory=ECGMeasurements)
    processing_metadata: dict[str, Any] = field(default_factory=dict)
    provenance: Provenance = field(default_factory=Provenance)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "source_document_id": self.source_document_id,
            "image_quality": self.image_quality,
            "calibration": self.calibration,
            "paper_speed": self.paper_speed_mm_s,
            "gain": self.gain_mm_mv,
            "leads": [lead.to_dict() for lead in self.leads],
            "measurements": self.measurements.to_dict(),
            "processing_metadata": self.processing_metadata,
            "provenance": self.provenance.to_dict(),
        }


def analyze_ecg_document(*_args: Any, **_kwargs: Any) -> ECGRecord:
    """Contract for the full image -> ECG pipeline.

    Lead segmentation and trace extraction from arbitrary ECG photos are not
    implemented in this release.  Calling this function fails explicitly rather
    than returning an empty or simulated waveform.
    """
    raise ModuleNotImplementedError(
        "ECG image pipeline (perspective correction, grid calibration, lead "
        "segmentation and trace extraction) is not implemented in this release. "
        "Calibration, digitisation and R-peak primitives are available and "
        "unit-tested, but the end-to-end image analysis is pending."
    )


CLINICAL_DISCLAIMER = (
    "ECG measurements are research outputs and must be reviewed by a qualified "
    "clinician. They are not a diagnosis or a medical device output."
)
