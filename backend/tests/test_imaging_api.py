from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from fixtures.dicom_synthetic import synthetic_ct


def _upload(client: TestClient, headers: dict[str, str], data: bytes | None = None):
    return client.post(
        "/api/v1/imaging/dicom",
        headers=headers,
        files={"file": ("synthetic_ct.dcm", data or synthetic_ct(), "application/dicom")},
    )


def test_dicom_upload_study_series_preview(
    client: TestClient, researcher_headers: dict[str, str]
) -> None:
    synthetic_ct_bytes = synthetic_ct()
    response = _upload(client, researcher_headers, synthetic_ct_bytes)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["created"] is True
    assert body["study"]["study_instance_uid"]
    assert body["series"]["modality"] == "CT"
    assert body["instance"]["anonymized"] is True
    assert body["instance"]["rows"] == 8
    assert body["instance"]["columns"] == 8
    assert body["study"]["patient_hash"]
    assert "Test^Patient" not in response.text
    assert "MRN-12345" not in response.text

    study_id = body["study"]["id"]
    series_id = body["series"]["id"]
    instance_id = body["instance"]["id"]

    studies = client.get("/api/v1/imaging/studies", headers=researcher_headers)
    assert studies.status_code == 200
    assert any(item["id"] == study_id for item in studies.json())

    detail = client.get(f"/api/v1/imaging/studies/{study_id}", headers=researcher_headers)
    assert detail.status_code == 200
    assert detail.json()["series"][0]["instance_count"] == 1

    instances = client.get(
        f"/api/v1/imaging/series/{series_id}/instances", headers=researcher_headers
    )
    assert instances.status_code == 200
    assert instances.json()[0]["sop_instance_uid"]

    preview = client.get(
        f"/api/v1/imaging/instances/{instance_id}/preview", headers=researcher_headers
    )
    assert preview.status_code == 200
    assert preview.content.startswith(b"\x89PNG\r\n\x1a\n")

    dicom_file = client.get(
        f"/api/v1/imaging/instances/{instance_id}/file", headers=researcher_headers
    )
    assert dicom_file.status_code == 200
    assert dicom_file.content[128:132] == b"DICM"

    duplicate = _upload(client, researcher_headers, synthetic_ct_bytes)
    assert duplicate.status_code == 201
    assert duplicate.json()["created"] is False
    assert duplicate.json()["instance"]["sop_instance_uid"] == body["instance"]["sop_instance_uid"]


def test_dicom_upload_permissions(client: TestClient, viewer_headers: dict[str, str]) -> None:
    response = _upload(client, viewer_headers)
    assert response.status_code == 403


def test_orthanc_status_is_optional(client: TestClient, researcher_headers: dict[str, str]) -> None:
    response = client.get("/api/v1/imaging/orthanc/status", headers=researcher_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["configured"] is False
    assert body["enabled"] is False
    assert "disabled" in body["error"]


def test_model_registry_and_blocked_inference(
    client: TestClient,
    admin_headers: dict[str, str],
    researcher_headers: dict[str, str],
) -> None:
    upload = _upload(client, researcher_headers).json()
    series_id = upload["series"]["id"]

    created = client.post(
        "/api/v1/imaging/models",
        headers=admin_headers,
        json={
            "name": "synthetic-segmentation",
            "task_type": "segmentation",
            "framework": "monai",
            "version": "0.0-test",
            "license": "Apache-2.0",
            "weight_path": "missing.pt",
            "metadata": {"adapter": "torchscript_2d"},
            "description": "Test registry entry; no real weights.",
        },
    )
    assert created.status_code == 201, created.text
    model = created.json()
    assert model["status"] == "registered"
    assert model["model_metadata"]["weight_path"] == "missing.pt"

    listed = client.get("/api/v1/imaging/models", headers=researcher_headers)
    assert listed.status_code == 200
    assert any(item["id"] == model["id"] for item in listed.json())

    runtime = client.get(
        f"/api/v1/imaging/models/{model['id']}/runtime", headers=researcher_headers
    )
    assert runtime.status_code == 200
    assert runtime.json()["weights_present"] is False

    inference = client.post(
        "/api/v1/imaging/inference",
        headers=researcher_headers,
        json={"series_id": series_id, "model_id": model["id"], "options": {}},
    )
    assert inference.status_code == 409
    assert "no weights" in inference.json()["detail"].lower()

    tasks = client.get("/api/v1/imaging/inference", headers=researcher_headers)
    assert tasks.status_code == 200
    assert tasks.json() == []


@pytest.mark.ocr
def test_torchscript_inference_pipeline(
    client: TestClient,
    admin_headers: dict[str, str],
    researcher_headers: dict[str, str],
    tmp_path,
) -> None:
    import time

    import torch

    model_path = tmp_path / "synthetic_segmentation.pt"
    module = torch.nn.Sequential(
        torch.nn.Conv2d(1, 1, kernel_size=1),
        torch.nn.Sigmoid(),
    )
    traced = torch.jit.trace(module, torch.zeros(1, 1, 16, 16))
    traced.save(str(model_path))

    upload = _upload(client, researcher_headers).json()
    series_id = upload["series"]["id"]
    created = client.post(
        "/api/v1/imaging/models",
        headers=admin_headers,
        json={
            "name": "synthetic-torchscript-seg",
            "task_type": "segmentation",
            "framework": "torchscript",
            "version": "test",
            "metadata": {
                "adapter": "torchscript_2d",
                "weight_path": str(model_path),
                "input_size": [16, 16],
                "threshold": 0.2,
            },
        },
    )
    assert created.status_code == 201, created.text
    model_id = created.json()["id"]
    task = client.post(
        "/api/v1/imaging/inference",
        headers=researcher_headers,
        json={"series_id": series_id, "model_id": model_id, "options": {"threshold": 0.2}},
    )
    assert task.status_code == 201, task.text
    task_id = task.json()["id"]

    deadline = time.time() + 120
    body = None
    while time.time() < deadline:
        response = client.get(f"/api/v1/imaging/inference/{task_id}", headers=researcher_headers)
        assert response.status_code == 200
        body = response.json()
        if body["status"] in {"succeeded", "failed"}:
            break
        time.sleep(0.2)
    assert body["status"] == "succeeded", body.get("error_message")
    result = body["result"]
    assert result["adapter"] == "torchscript_2d"
    assert result["slices"] == 1
    assert result["clinical"] is False
    assert 0.0 <= result["positive_fraction"] <= 1.0
    assert result["mask_key"] and result["overlay_key"]

    overlay = client.get(f"/api/v1/imaging/inference/{task_id}/overlay", headers=researcher_headers)
    assert overlay.status_code == 200
    assert overlay.content.startswith(b"\x89PNG")
    mask = client.get(f"/api/v1/imaging/inference/{task_id}/mask", headers=researcher_headers)
    assert mask.status_code == 200
    assert mask.content[:2] == b"PK"
