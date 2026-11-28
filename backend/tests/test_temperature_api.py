from __future__ import annotations

import io
import json
import time

import pytest
from fastapi.testclient import TestClient
from fixtures.temperature_synthetic import (
    PULSE,
    RESPIRATION,
    TEMPERATURES,
    build_temperature_chart,
)
from PIL import Image


def _upload_chart(client: TestClient, headers: dict[str, str], name: str = "chart.png") -> dict:
    fixture = build_temperature_chart()
    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": (name, fixture.png, "image/png")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _start(client: TestClient, headers: dict[str, str], document_id: str, page: int = 1) -> dict:
    response = client.post(
        f"/api/v1/documents/{document_id}/temperature",
        headers=headers,
        json={"page_number": page},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _wait(
    client: TestClient, headers: dict[str, str], record_id: str, timeout: float = 180.0
) -> dict:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        response = client.get(f"/api/v1/temperature/{record_id}", headers=headers)
        assert response.status_code == 200, response.text
        last = response.json()
        if last["status"] in {"succeeded", "failed", "cancelled"}:
            return last
        time.sleep(0.3)
    raise AssertionError(f"Temperature analysis did not finish: {last}")


@pytest.mark.ocr
def test_temperature_api_end_to_end(
    client: TestClient,
    researcher_headers: dict[str, str],
    reviewer_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    document = _upload_chart(client, researcher_headers)
    started = _start(client, researcher_headers, document["id"])
    record = _wait(client, researcher_headers, started["id"])
    assert record["status"] == "succeeded", record.get("error_message")
    assert record["measurement_type"] == "axillary"
    assert record["series_count"] == 4
    report = record["report"]
    assert report["timestamps"][0] == "2026-01-01T08:00"
    temperature = [point["value"] for point in report["series"]["temperature"]]
    pulse = [point["value"] for point in report["series"]["pulse"]]
    respiration = [point["value"] for point in report["series"]["respiration"]]
    for actual, expected in zip(temperature, TEMPERATURES, strict=True):
        assert actual == pytest.approx(expected, abs=0.2)
    for actual, expected in zip(pulse, PULSE, strict=True):
        assert actual == pytest.approx(expected, abs=2.0)
    for actual, expected in zip(respiration, RESPIRATION, strict=True):
        assert actual == pytest.approx(expected, abs=1.5)
    assert len(report["blood_pressure"]) == 2
    assert report["blood_pressure"][0]["systolic"] == 122
    assert report["provenance"]["algorithm"] == "temperature_chart_pipeline_v1"

    # Manual correction is append-only and visible in exports.
    correction = client.post(
        f"/api/v1/temperature/{record['id']}/corrections",
        headers=reviewer_headers,
        json={
            "series": "temperature",
            "point_index": 0,
            "revised_value": 37.4,
            "reason": "Checked against source chart",
        },
    )
    assert correction.status_code == 201, correction.text
    detail = client.get(f"/api/v1/temperature/{record['id']}", headers=researcher_headers)
    assert detail.status_code == 200
    assert len(detail.json()["corrections"]) == 1
    assert detail.json()["report"]["series"]["temperature"][0]["value"] == pytest.approx(
        TEMPERATURES[0], abs=0.2
    )

    export = client.get(
        f"/api/v1/temperature/{record['id']}/export?format=json",
        headers=researcher_headers,
    )
    assert export.status_code == 200
    payload = json.loads(export.content)
    assert payload["record"]["series"]["temperature"][0]["value"] == pytest.approx(37.4)
    assert payload["corrections"][0]["original_value"] == pytest.approx(TEMPERATURES[0], abs=0.2)

    csv_export = client.get(
        f"/api/v1/temperature/{record['id']}/export?format=csv",
        headers=researcher_headers,
    )
    assert csv_export.status_code == 200
    text = csv_export.content.decode("utf-8-sig")
    assert text.startswith("timestamp,series,value,unit,original_value,reviewed_value")
    assert "temperature" in text and "37.4" in text

    audit = client.get("/api/v1/system/audit-logs", headers=admin_headers)
    actions = {entry["action"] for entry in audit.json()}
    assert "temperature_task_created" in actions
    assert "temperature_task_finished" in actions
    assert "temperature_corrected" in actions


@pytest.mark.ocr
def test_temperature_multi_page_merge(
    client: TestClient, researcher_headers: dict[str, str]
) -> None:
    first = build_temperature_chart(start_date="2026-01-01")
    second = build_temperature_chart(start_date="2026-01-03")
    images = [
        Image.open(io.BytesIO(first.png)).convert("RGB"),
        Image.open(io.BytesIO(second.png)).convert("RGB"),
    ]
    buffer = io.BytesIO()
    images[0].save(buffer, format="TIFF", save_all=True, append_images=images[1:])
    upload = client.post(
        "/api/v1/documents",
        headers=researcher_headers,
        files={"file": ("two_pages.tiff", buffer.getvalue(), "image/tiff")},
    )
    assert upload.status_code == 201, upload.text
    document = upload.json()
    assert document["page_count"] == 2

    record_one = _wait(
        client,
        researcher_headers,
        _start(client, researcher_headers, document["id"], 1)["id"],
    )
    record_two = _wait(
        client,
        researcher_headers,
        _start(client, researcher_headers, document["id"], 2)["id"],
    )
    assert record_one["status"] == "succeeded"
    assert record_two["status"] == "succeeded"

    merged = client.post(
        "/api/v1/temperature/merge",
        headers=researcher_headers,
        json={"record_ids": [record_one["id"], record_two["id"]]},
    )
    assert merged.status_code == 200, merged.text
    body = merged.json()
    assert body["series_count"] == 4
    assert body["report"]["provenance"]["algorithm"] == "temperature_chart_merge_v1"
    assert len(body["report"]["provenance"]["merged_from"]) == 2
    timestamps = [point["timestamp"] for point in body["report"]["series"]["temperature"]]
    assert timestamps == sorted(timestamps)
    assert len(timestamps) == 25  # 13 + 13, with one overlapping timestamp
    assert any("Merged report" in warning for warning in body["report"]["warnings"])
