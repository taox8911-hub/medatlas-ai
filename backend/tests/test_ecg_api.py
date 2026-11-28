from __future__ import annotations

import io
import json
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient
from fixtures.ecg_synthetic import build_synthetic_ecg


def _upload_ecg(client: TestClient, headers: dict[str, str]) -> dict:
    fixture = build_synthetic_ecg(heart_rate_bpm=75.0)
    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("synthetic_ecg.png", fixture.png, "image/png")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _start_ecg(client: TestClient, headers: dict[str, str], document_id: str) -> dict:
    response = client.post(
        f"/api/v1/documents/{document_id}/ecg",
        headers=headers,
        json={
            "page_number": 1,
            "paper_speed_mm_s": 25.0,
            "gain_mm_mv": 10.0,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _wait_ecg(
    client: TestClient, headers: dict[str, str], record_id: str, timeout: float = 180.0
) -> dict:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        response = client.get(f"/api/v1/ecg/{record_id}", headers=headers)
        assert response.status_code == 200, response.text
        last = response.json()
        if last["status"] in {"succeeded", "failed", "cancelled"}:
            return last
        time.sleep(0.3)
    raise AssertionError(f"ECG analysis did not finish: {last}")


@pytest.mark.ocr
def test_ecg_api_end_to_end(
    client: TestClient,
    researcher_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    document = _upload_ecg(client, researcher_headers)
    started = _start_ecg(client, researcher_headers, document["id"])
    record = _wait_ecg(client, researcher_headers, started["id"])
    assert record["status"] == "succeeded", record.get("error_message")
    assert record["leads_count"] == 12
    assert record["heart_rate_bpm"] == pytest.approx(75.0, abs=4.0)
    report = record["report"]
    assert report["paper_speed"] == 25.0
    assert report["gain"] == 10.0
    assert len(report["leads"]) == 12
    lead_names = {lead["lead"] for lead in report["leads"]}
    assert lead_names == {
        "I",
        "II",
        "III",
        "aVR",
        "aVL",
        "aVF",
        "V1",
        "V2",
        "V3",
        "V4",
        "V5",
        "V6",
    }
    for lead in report["leads"]:
        assert lead["amplitude_unit"] == "mV"
        assert lead["time_unit"] == "s"
        assert lead["sampling_rate"] == pytest.approx(500.0)
        assert len(lead["samples"]) > 500
        assert lead["raw_samples"]
        assert len(lead["source_region"]["bbox"]) == 4
    assert report["measurements"]["r_peaks_s"]
    assert report["provenance"]["algorithm"] == "ecg_image_pipeline_v1"
    assert "not a clinical diagnosis" in report["processing_metadata"]["disclaimer"]
    assert report["image_quality"]["score"] > 0

    listing = client.get(f"/api/v1/documents/{document['id']}/ecg", headers=researcher_headers)
    assert listing.status_code == 200
    assert any(item["id"] == record["id"] for item in listing.json())

    json_export = client.get(
        f"/api/v1/ecg/{record['id']}/export?format=json", headers=researcher_headers
    )
    assert json_export.status_code == 200
    payload = json.loads(json_export.content)
    assert payload["record"]["measurements"]["heart_rate_bpm"] == pytest.approx(75.0, abs=4.0)
    assert "disclaimer" in payload

    csv_export = client.get(
        f"/api/v1/ecg/{record['id']}/export?format=csv", headers=researcher_headers
    )
    assert csv_export.status_code == 200
    text = csv_export.content.decode("utf-8-sig")
    assert text.startswith("lead,sample_index,time_s,amplitude_mv")
    assert "\nII," in text

    npz_export = client.get(
        f"/api/v1/ecg/{record['id']}/export?format=npz", headers=researcher_headers
    )
    assert npz_export.status_code == 200
    arrays = np.load(io.BytesIO(npz_export.content))
    assert "II" in arrays
    assert "II_raw" in arrays
    assert "metadata" in arrays
    metadata = json.loads(str(arrays["metadata"]))
    assert metadata["amplitude_unit"] == "mV"
    assert metadata["calibration"]["small_grid_px"] == pytest.approx(8.0, abs=0.6)

    audit = client.get("/api/v1/system/audit-logs", headers=admin_headers)
    actions = {entry["action"] for entry in audit.json()}
    assert "ecg_task_created" in actions
    assert "ecg_task_finished" in actions
    assert "ecg_exported" in actions


@pytest.mark.ocr
def test_ecg_requires_document_and_page(
    client: TestClient, researcher_headers: dict[str, str]
) -> None:
    missing = client.post(
        "/api/v1/documents/does-not-exist/ecg",
        headers=researcher_headers,
        json={"paper_speed_mm_s": 25.0, "gain_mm_mv": 10.0},
    )
    assert missing.status_code == 404

    document = _upload_ecg(client, researcher_headers)
    bad_page = client.post(
        f"/api/v1/documents/{document['id']}/ecg",
        headers=researcher_headers,
        json={"page_number": 99, "paper_speed_mm_s": 25.0, "gain_mm_mv": 10.0},
    )
    assert bad_page.status_code == 404
