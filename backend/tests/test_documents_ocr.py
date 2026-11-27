from __future__ import annotations

import csv
import io
import json

import pytest
from fastapi.testclient import TestClient

from tests.conftest import ocr_image_bytes, text_pdf_bytes, wait_for_task


def _upload_pdf(client: TestClient, headers: dict[str, str]) -> dict:
    response = client.post(
        "/api/v1/documents",
        headers=headers,
        files={"file": ("synthetic_medical_report.pdf", text_pdf_bytes(), "application/pdf")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_pdf_ocr_review_export_flow(
    client: TestClient,
    researcher_headers: dict[str, str],
    reviewer_headers: dict[str, str],
    admin_headers: dict[str, str],
) -> None:
    document = _upload_pdf(client, researcher_headers)
    document_id = document["id"]
    assert document["page_count"] == 2
    assert len(document["sha256"]) == 64
    assert document["document_type"] == "other"

    detail = client.get(f"/api/v1/documents/{document_id}", headers=researcher_headers)
    assert detail.status_code == 200
    assert len(detail.json()["pages"]) == 2
    assert detail.json()["pages"][0]["has_text_layer"] is True

    image = client.get(f"/api/v1/documents/{document_id}/pages/1/image", headers=researcher_headers)
    assert image.status_code == 200
    assert image.content.startswith(b"\x89PNG\r\n\x1a\n")

    started = client.post(
        f"/api/v1/documents/{document_id}/ocr",
        headers=researcher_headers,
        json={"engine": "auto"},
    )
    assert started.status_code == 201, started.text
    task = wait_for_task(client, researcher_headers, started.json()["id"])
    assert task["status"] == "succeeded", task
    assert task["progress"] == 100
    assert len(task["results"]) == 2

    page_one = task["results"][0]
    assert page_one["text_source"] == "pdf_text_layer"
    assert page_one["engine"] == "pdfium"
    texts = [block["text"] for block in page_one["blocks"] if block["type"] == "text"]
    combined = "\n".join(texts)
    assert "Patient Name: Alice" in combined
    for block in page_one["blocks"]:
        assert len(block["bbox"]) == 4
        assert block["source"]["page_number"] == 1
        assert block["source"]["extraction_method"] == "pdf_text_layer"
        assert block["normalized_text"]
    candidates = page_one["result_metadata"]["candidate_fields"]
    assert any(candidate["field"] == "patient_name" for candidate in candidates)
    assert all(candidate["review_required"] for candidate in candidates)

    page_two = task["results"][1]
    assert "follow-up" in page_two["raw_text"]

    export = client.get(
        f"/api/v1/documents/{document_id}/export?format=json", headers=researcher_headers
    )
    assert export.status_code == 200, export.text
    payload = json.loads(export.content)
    assert payload["document"]["id"] == document_id
    assert len(payload["pages"]) == 2
    assert payload["engine"] == "rapidocr"
    assert payload["disclaimer"]

    csv_export = client.get(
        f"/api/v1/documents/{document_id}/export?format=csv", headers=researcher_headers
    )
    assert csv_export.status_code == 200
    rows = list(csv.DictReader(io.StringIO(csv_export.content.decode("utf-8-sig"))))
    assert rows and rows[0]["document_id"] == document_id
    assert any("Alice" in row["text"] for row in rows)

    reviews = client.get("/api/v1/reviews", headers=reviewer_headers)
    assert reviews.status_code == 200
    review = next(r for r in reviews.json() if r["document_id"] == document_id)
    assert review["status"] == "pending"

    target_block = next(block for block in page_one["blocks"] if "Alice" in block["text"])
    revision = client.post(
        f"/api/v1/reviews/{review['id']}/revisions",
        headers=reviewer_headers,
        json={
            "result_id": page_one["id"],
            "page_number": 1,
            "block_id": target_block["block_id"],
            "field_path": "text",
            "original_value": target_block["text"],
            "revised_value": "Patient Name: Alice Chen",
            "reason": "Corrected surname from source document",
        },
    )
    assert revision.status_code == 201, revision.text

    reviewed_export = client.get(
        f"/api/v1/documents/{document_id}/export?format=json", headers=researcher_headers
    )
    reviewed_payload = json.loads(reviewed_export.content)
    revised_blocks = [
        block
        for page in reviewed_payload["pages"]
        for block in page["blocks"]
        if block["block_id"] == target_block["block_id"]
    ]
    assert revised_blocks[0]["text"] == target_block["text"]
    assert revised_blocks[0]["reviewed_text"] == "Patient Name: Alice Chen"
    assert reviewed_payload["review"]["revisions"][0]["reason"]

    approved = client.post(
        f"/api/v1/reviews/{review['id']}/approve",
        headers=reviewer_headers,
        json={"note": "Checked against source"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    rejected_revision = client.post(
        f"/api/v1/reviews/{review['id']}/revisions",
        headers=reviewer_headers,
        json={
            "result_id": page_one["id"],
            "page_number": 1,
            "block_id": target_block["block_id"],
            "revised_value": "should fail",
        },
    )
    assert rejected_revision.status_code == 409

    dashboard = client.get("/api/v1/dashboard/stats", headers=researcher_headers)
    assert dashboard.status_code == 200
    stats = dashboard.json()
    assert stats["documents_total"] >= 1
    assert stats["ocr_tasks_total"] >= 1
    assert stats["review_approved"] >= 1
    assert "actual_inference_devices" in stats["gpu"]

    audit = client.get("/api/v1/system/audit-logs", headers=admin_headers)
    assert audit.status_code == 200
    actions = {entry["action"] for entry in audit.json()}
    assert {"document_uploaded", "ocr_task_created", "review_approved"} <= actions


def test_rerun_ocr_supersedes_open_review(
    client: TestClient,
    researcher_headers: dict[str, str],
    reviewer_headers: dict[str, str],
) -> None:
    document = _upload_pdf(client, researcher_headers)
    first = client.post(
        f"/api/v1/documents/{document['id']}/ocr",
        headers=researcher_headers,
        json={"engine": "auto"},
    )
    assert first.status_code == 201
    first_task = wait_for_task(client, researcher_headers, first.json()["id"])
    assert first_task["status"] == "succeeded"

    reviews_before = client.get("/api/v1/reviews", headers=reviewer_headers).json()
    old_review = next(r for r in reviews_before if r["document_id"] == document["id"])

    second = client.post(
        f"/api/v1/documents/{document['id']}/ocr",
        headers=researcher_headers,
        json={"engine": "auto"},
    )
    assert second.status_code == 201
    second_task = wait_for_task(client, researcher_headers, second.json()["id"])
    assert second_task["status"] == "succeeded"

    reviews_after = client.get("/api/v1/reviews", headers=reviewer_headers).json()
    document_reviews = sorted(
        (r for r in reviews_after if r["document_id"] == document["id"]),
        key=lambda r: r["created_at"],
    )
    assert len(document_reviews) == 2
    latest_review = document_reviews[-1]
    assert latest_review["ocr_task_id"] == second_task["id"]
    assert latest_review["status"] == "pending"
    superseded = next(r for r in document_reviews if r["id"] == old_review["id"])
    assert superseded["status"] == "rejected"
    assert "Superseded" in (superseded["note"] or "")

    export = client.get(
        f"/api/v1/documents/{document['id']}/export?format=json",
        headers=researcher_headers,
    )
    assert export.status_code == 200
    assert export.json()["task_id"] == second_task["id"]


@pytest.mark.ocr
def test_image_ocr_runs_real_model(client: TestClient, researcher_headers: dict[str, str]) -> None:
    response = client.post(
        "/api/v1/documents",
        headers=researcher_headers,
        files={"file": ("synthetic_ocr.png", ocr_image_bytes(), "image/png")},
    )
    assert response.status_code == 201, response.text
    document = response.json()
    assert document["page_count"] == 1

    started = client.post(
        f"/api/v1/documents/{document['id']}/ocr",
        headers=researcher_headers,
        json={"engine": "auto"},
    )
    assert started.status_code == 201, started.text
    task = wait_for_task(client, researcher_headers, started.json()["id"], timeout=180)
    assert task["status"] == "succeeded", task
    result = task["results"][0]
    assert result["text_source"] == "ocr"
    assert result["blocks"], "OCR returned no blocks"
    combined = result["raw_text"].upper().replace(" ", "")
    assert "MEDATLAS" in combined
    assert "12345" in combined
    confidences = [b["confidence"] for b in result["blocks"] if b["confidence"] is not None]
    assert confidences and min(confidences) > 0.5
    assert result["engine_version"]


def test_rejects_mismatched_file_content(
    client: TestClient, researcher_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/documents",
        headers=researcher_headers,
        files={"file": ("fake.pdf", b"this is not a pdf", "application/pdf")},
    )
    assert response.status_code == 422
    assert "PDF" in response.json()["detail"]


def test_rejects_unsupported_extension(
    client: TestClient, researcher_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/documents",
        headers=researcher_headers,
        files={"file": ("document.exe", b"MZ", "application/octet-stream")},
    )
    assert response.status_code == 422


def test_content_type_is_derived_from_validated_content(
    client: TestClient, researcher_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/documents",
        headers=researcher_headers,
        files={"file": ("spoofed.pdf", text_pdf_bytes(), "text/html")},
    )
    assert response.status_code == 201
    document = response.json()
    assert document["content_type"] == "application/pdf"
    original = client.get(f"/api/v1/documents/{document['id']}/file", headers=researcher_headers)
    assert original.status_code == 200
    assert original.headers["content-type"].startswith("application/pdf")
    assert original.headers["x-content-type-options"] == "nosniff"


def test_delete_document_removes_storage(
    client: TestClient, researcher_headers: dict[str, str], admin_headers: dict[str, str]
) -> None:
    document = _upload_pdf(client, researcher_headers)
    response = client.delete(f"/api/v1/documents/{document['id']}", headers=admin_headers)
    assert response.status_code == 204
    missing = client.get(f"/api/v1/documents/{document['id']}", headers=researcher_headers)
    assert missing.status_code == 404
