"""ECG data contracts shared by the API, workers and exporters."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from modules.common import Provenance


@dataclass
class ECGLead:
    lead_name: str
    samples_mv: list[float]
    sampling_rate: float
    amplitude_unit: str = "mV"
    time_unit: str = "s"
    time_start_s: float = 0.0
    raw_samples_mv: list[float] = field(default_factory=list)
    source_region: dict[str, Any] = field(default_factory=dict)
    quality: dict[str, Any] = field(default_factory=dict)
    processing: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = {
            "lead": self.lead_name,
            "samples": self.samples_mv,
            "sampling_rate": self.sampling_rate,
            "amplitude_unit": self.amplitude_unit,
            "time_unit": self.time_unit,
            "time_start_s": self.time_start_s,
            "source_region": self.source_region,
            "quality": self.quality,
            "processing": self.processing,
        }
        if self.raw_samples_mv:
            payload["raw_samples"] = self.raw_samples_mv
        return payload


@dataclass
class ECGMeasurements:
    rr_intervals_s: list[float] = field(default_factory=list)
    heart_rate_bpm: float | None = None
    r_peaks_s: list[float] = field(default_factory=list)
    heart_rate_variability_sdnn_ms: float | None = None
    algorithm: str = "scipy_find_peaks_v1"
    lead_name: str | None = None
    parameters: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "rr_intervals_s": self.rr_intervals_s,
            "heart_rate_bpm": self.heart_rate_bpm,
            "r_peaks_s": self.r_peaks_s,
            "heart_rate_variability_sdnn_ms": self.heart_rate_variability_sdnn_ms,
            "algorithm": self.algorithm,
            "lead_name": self.lead_name,
            "parameters": self.parameters,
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


def analyze_ecg_document(
    image_bytes: bytes,
    *,
    source_document_id: str,
    page_number: int = 1,
    options: Any = None,
    ocr_engine: Any = None,
) -> ECGRecord:
    """Run the ECG image pipeline. See ``pipeline.analyze_ecg_image``."""
    from modules.medical_chart.ecg.pipeline import analyze_ecg_image

    return analyze_ecg_image(
        image_bytes,
        source_document_id=source_document_id,
        page_number=page_number,
        options=options,
        ocr_engine=ocr_engine,
    )


CLINICAL_DISCLAIMER = (
    "ECG measurements are research outputs and must be reviewed by a qualified "
    "clinician. They are not a clinical diagnosis or a medical device output."
)
