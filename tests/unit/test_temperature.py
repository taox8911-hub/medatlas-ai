from __future__ import annotations

import cv2
import numpy as np
import pytest
from fixtures.temperature_synthetic import (
    PAIN,
    PULSE,
    RESPIRATION,
    TEMPERATURES,
    build_temperature_chart,
)

from modules.common import QualityInsufficientError
from modules.medical_chart.temperature.pipeline import (
    TemperatureAnalysisOptions,
    analyze_temperature_chart,
    detect_chart_grid,
)


@pytest.mark.ocr
def test_temperature_chart_end_to_end() -> None:
    from modules.ocr.engines import create_engine

    fixture = build_temperature_chart()
    record = analyze_temperature_chart(
        fixture.png,
        source_document_id="synthetic-chart",
        options=TemperatureAnalysisOptions(),
        ocr_engine=create_engine("rapidocr", "cpu"),
    )
    assert record.measurement_type == "axillary"
    assert {entry.series for entry in record.legend} >= {
        "temperature",
        "pulse",
        "respiration",
        "pain",
    }
    assert set(record.series) == {"temperature", "pulse", "respiration", "pain"}
    assert record.timestamps[0] == "2026-01-01T08:00"
    assert record.timestamps[2] == "2026-01-01T16:00"
    assert record.image_quality["columns"] == 13

    for actual, expected in zip(
        [point.value for point in record.series["temperature"]],
        TEMPERATURES,
        strict=True,
    ):
        assert actual == pytest.approx(expected, abs=0.2)
    for actual, expected in zip(
        [point.value for point in record.series["pulse"]], PULSE, strict=True
    ):
        assert actual == pytest.approx(expected, abs=2.0)
    for actual, expected in zip(
        [point.value for point in record.series["respiration"]],
        RESPIRATION,
        strict=True,
    ):
        assert actual == pytest.approx(expected, abs=1.5)
    for actual, expected in zip(
        [point.value for point in record.series["pain"]], PAIN, strict=True
    ):
        assert actual == pytest.approx(expected, abs=0.4)

    assert len(record.blood_pressure) == 2
    assert record.blood_pressure[0]["systolic"] == 122
    assert record.blood_pressure[0]["diastolic"] == 78
    assert record.blood_pressure[0]["timestamp"] == "2026-01-01T08:00"
    assert record.blood_pressure[1]["systolic"] == 118

    temperature = record.series["temperature"][0]
    assert temperature.unit == "°C"
    assert temperature.timestamp == "2026-01-01T08:00"
    assert temperature.pixel_x > 0 and temperature.pixel_y > 0
    assert record.provenance.algorithm == "temperature_chart_pipeline_v1"


@pytest.mark.ocr
def test_temperature_measurement_type_is_unknown_without_legend_type() -> None:
    from modules.ocr.engines import create_engine

    fixture = build_temperature_chart(temperature_label="Temperature")
    record = analyze_temperature_chart(
        fixture.png,
        source_document_id="synthetic-chart",
        options=TemperatureAnalysisOptions(),
        ocr_engine=create_engine("rapidocr", "cpu"),
    )
    assert record.measurement_type == "unknown"
    assert any("measurement type is unknown" in warning for warning in record.warnings)


def test_chart_grid_detection_and_blank_image_failure() -> None:
    fixture = build_temperature_chart()
    image = cv2.imdecode(np.frombuffer(fixture.png, dtype=np.uint8), cv2.IMREAD_COLOR)
    bbox, vertical, horizontal, info = detect_chart_grid(image)
    assert len(vertical) == 13
    assert len(horizontal) == 8
    assert bbox[2] > bbox[0] and bbox[3] > bbox[1]
    assert info["confidence"] > 0.5

    blank = np.full((800, 1000, 3), 255, dtype=np.uint8)
    _, encoded = cv2.imencode(".png", blank)
    with pytest.raises(QualityInsufficientError):
        analyze_temperature_chart(
            encoded.tobytes(),
            source_document_id="blank",
            options=TemperatureAnalysisOptions(),
        )
