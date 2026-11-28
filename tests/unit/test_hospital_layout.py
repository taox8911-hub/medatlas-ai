from __future__ import annotations

import pytest
from fixtures.hospital_chart import build_hospital_chart

from modules.common import QualityInsufficientError
from modules.medical_chart.temperature import analyze_temperature_chart
from modules.medical_chart.temperature.pipeline import TemperatureAnalysisOptions


@pytest.mark.ocr
def test_hospital_layout_adapter() -> None:
    from modules.ocr.engines import create_engine

    fixture = build_hospital_chart()
    record = analyze_temperature_chart(
        fixture.png,
        source_document_id="hospital-synthetic",
        options=TemperatureAnalysisOptions(),
        ocr_engine=create_engine("rapidocr", "cpu"),
    )
    assert record.provenance.algorithm == "hospital_vitals_pipeline_v1"
    assert len(record.timestamps) == fixture.columns
    assert record.timestamps[0] == "2026-03-25T03:00"
    assert record.timestamps[1] == "2026-03-25T07:00"
    assert {"temperature", "pulse", "respiration", "pain"} <= set(record.series)
    assert len(record.series["temperature"]) >= 35
    assert len(record.series["pulse"]) >= 35
    assert len(record.series["respiration"]) >= 30
    assert record.series["temperature"][0].unit == "°C"
    assert record.series["pulse"][0].unit == "bpm"
    assert record.image_quality["columns"] == fixture.columns
    assert record.blood_pressure
    assert any(item["systolic"] == 120 for item in record.blood_pressure)
    assert any("Hospital layout adapter" in warning for warning in record.warnings)


@pytest.mark.ocr
def test_hospital_layout_manual_measurement_type() -> None:
    from modules.ocr.engines import create_engine

    fixture = build_hospital_chart()
    record = analyze_temperature_chart(
        fixture.png,
        source_document_id="hospital-synthetic",
        options=TemperatureAnalysisOptions(measurement_type_override="axillary"),
        ocr_engine=create_engine("rapidocr", "cpu"),
    )
    assert record.measurement_type == "axillary"
    assert record.axis["temperature_type"]["method"] == "manual_override"


def test_hospital_uniform_columns_rejects_non_grid() -> None:
    from modules.medical_chart.temperature.hospital_layout import _uniform_columns

    with pytest.raises(QualityInsufficientError):
        _uniform_columns([10, 20, 30])
