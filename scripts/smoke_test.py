#!/usr/bin/env python
"""End-to-end smoke test against a running MedAtlas AI API.

This exercises the real HTTP API and the configured OCR engine:

    login -> upload synthetic PDF -> OCR -> results -> review revision
    -> approve -> JSON/CSV export -> system info -> optional cleanup

Usage:
    python scripts/smoke_test.py --base-url http://localhost:8000 \
        --username admin --password '...'

Requires a running API and development dependencies (ReportLab) to generate
the synthetic PDF. No patient data is used.
"""

from __future__ import annotations

import argparse
import time
from io import BytesIO

import httpx


def build_pdf() -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    pdf.setFont("Helvetica", 14)
    pdf.drawString(72, height - 100, "Patient Name: Smoke Test")
    pdf.drawString(72, height - 130, "Gender: Female")
    pdf.drawString(72, height - 160, "Age: 42")
    pdf.drawString(72, height - 190, "Diagnosis: Hypertension")
    pdf.setFont("Helvetica", 12)
    pdf.drawString(72, height - 240, "WBC")
    pdf.drawString(200, height - 240, "6.2")
    pdf.drawString(280, height - 240, "10^9/L")
    pdf.drawString(72, height - 260, "RBC")
    pdf.drawString(200, height - 260, "4.8")
    pdf.drawString(280, height - 260, "10^12/L")
    pdf.showPage()
    pdf.drawString(72, height - 100, "Second page smoke test.")
    pdf.save()
    return buffer.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--username", default="admin")
    parser.add_argument("--password", required=True)
    parser.add_argument("--timeout", type=float, default=180.0)
    parser.add_argument("--keep", action="store_true", help="Keep the uploaded document.")
    args = parser.parse_args()

    client = httpx.Client(base_url=args.base_url.rstrip("/"), timeout=30.0)
    failures: list[str] = []

    def check(condition: bool, message: str) -> None:
        if condition:
            print(f"  PASS  {message}")
        else:
            failures.append(message)
            print(f"  FAIL  {message}")

    try:
        health = client.get("/health/ready")
        check(health.status_code == 200 and health.json()["ready"], "readiness")

        login = client.post(
            "/api/v1/auth/login",
            json={"username": args.username, "password": args.password},
        )
        check(login.status_code == 200, "login")
        if login.status_code != 200:
            return 1
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        print(f"  user  {login.json()['user']['username']} ({login.json()['user']['role']})")

        upload = client.post(
            "/api/v1/documents",
            headers=headers,
            files={"file": ("synthetic_smoke_report.pdf", build_pdf(), "application/pdf")},
        )
        check(upload.status_code == 201, "upload synthetic PDF")
        if upload.status_code != 201:
            print(upload.text)
            return 1
        document = upload.json()
        document_id = document["id"]
        check(document["page_count"] == 2, "PDF rendered to two pages")

        started = client.post(
            f"/api/v1/documents/{document_id}/ocr",
            headers=headers,
            json={"engine": "auto"},
        )
        check(started.status_code == 201, "OCR task created")
        task_id = started.json()["id"]

        deadline = time.time() + args.timeout
        task: dict = {}
        while time.time() < deadline:
            response = client.get(f"/api/v1/tasks/{task_id}", headers=headers)
            response.raise_for_status()
            task = response.json()
            if task["status"] in {"succeeded", "failed", "cancelled"}:
                break
            time.sleep(0.5)
        check(
            task.get("status") == "succeeded", f"OCR task succeeded (status={task.get('status')})"
        )
        if task.get("status") != "succeeded":
            print(f"  error {task.get('error_message')}")
            return 1

        results = task["results"]
        first = results[0]
        combined = "\n".join(block["text"] for block in first["blocks"])
        check(len(results) == 2, "two page results")
        check("Smoke Test" in combined, "recognised patient text")
        check(first["text_source"] == "pdf_text_layer", "digital text layer used")
        check(all(len(block["bbox"]) == 4 for block in first["blocks"]), "blocks retain bboxes")
        candidates = first["result_metadata"].get("candidate_fields", [])
        check(
            any(item["field"] == "patient_name" for item in candidates), "candidate field extracted"
        )

        export = client.get(f"/api/v1/documents/{document_id}/export?format=json", headers=headers)
        check(export.status_code == 200, "JSON export")
        payload = export.json() if export.status_code == 200 else {}
        check(len(payload.get("pages", [])) == 2, "export contains two pages")

        csv_export = client.get(
            f"/api/v1/documents/{document_id}/export?format=csv", headers=headers
        )
        check(csv_export.status_code == 200 and b"document_id" in csv_export.content, "CSV export")

        reviews = client.get("/api/v1/reviews", headers=headers).json()
        review = next((item for item in reviews if item["document_id"] == document_id), None)
        check(review is not None, "review task created")
        if review:
            block = next((item for item in first["blocks"] if "Smoke Test" in item["text"]), None)
            check(block is not None, "target block found")
            if block:
                revision = client.post(
                    f"/api/v1/reviews/{review['id']}/revisions",
                    headers=headers,
                    json={
                        "result_id": first["id"],
                        "page_number": 1,
                        "block_id": block["block_id"],
                        "field_path": "text",
                        "original_value": block["text"],
                        "revised_value": "Patient Name: Smoke Test (reviewed)",
                        "reason": "smoke test revision",
                    },
                )
                check(revision.status_code == 201, "append-only revision accepted")
                approved = client.post(
                    f"/api/v1/reviews/{review['id']}/approve",
                    headers=headers,
                    json={"note": "smoke test approval"},
                )
                check(approved.status_code == 200, "review approved")
                reviewed_export = client.get(
                    f"/api/v1/documents/{document_id}/export?format=json", headers=headers
                ).json()
                reviewed_blocks = [
                    item
                    for page in reviewed_export["pages"]
                    for item in page["blocks"]
                    if item.get("reviewed_text")
                ]
                check(bool(reviewed_blocks), "export includes reviewed_text")

        system = client.get("/api/v1/system/info", headers=headers)
        check(system.status_code == 200, "system info")
        if system.status_code == 200:
            info = system.json()
            features = {item["key"]: item["status"] for item in info["features"]}
            check(features.get("ecg_digitization") == "interface_only", "ECG status is honest")
            check(features.get("monai") == "not_implemented", "MONAI status is honest")
            print(f"  OCR device: {info['ocr']['device']}")
            print(f"  GPU count: {len(info['gpu']['gpus'])}")

        dashboard = client.get("/api/v1/dashboard/stats", headers=headers)
        check(dashboard.status_code == 200, "dashboard statistics")

        if not args.keep:
            deleted = client.delete(f"/api/v1/documents/{document_id}", headers=headers)
            check(deleted.status_code == 204, "cleanup document")
        else:
            print(f"  kept document {document_id}")
    finally:
        client.close()

    if failures:
        print(f"\n{len(failures)} check(s) failed:")
        for failure in failures:
            print(f" - {failure}")
        return 1
    print("\nAll smoke checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
