"""Data integrity and provenance validation helpers."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass
class IntegrityIssue:
    code: str
    message: str
    severity: str = "error"


@dataclass
class IntegrityReport:
    ok: bool
    issues: list[IntegrityIssue] = field(default_factory=list)
    checks: dict[str, bool] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "issues": [
                {"code": i.code, "message": i.message, "severity": i.severity} for i in self.issues
            ],
            "checks": self.checks,
        }


def verify_file_checksum(data: bytes, expected_sha256: str) -> tuple[bool, str]:
    actual = sha256_bytes(data)
    return actual == expected_sha256.lower(), actual


def verify_page_count(expected: int, pages: list[Any]) -> bool:
    return expected > 0 and len(pages) == expected


def verify_ocr_export(payload: dict[str, Any]) -> IntegrityReport:
    """Validate an OCR export before it is handed to a user or another system.

    An empty page list is rejected: a successful export must contain real
    recognised text or an explicit empty-page marker produced by the pipeline.
    """
    issues: list[IntegrityIssue] = []
    checks: dict[str, bool] = {}

    document_id = payload.get("document_id") or (payload.get("document") or {}).get("id")
    checks["document_id_present"] = bool(document_id)
    if not document_id:
        issues.append(IntegrityIssue("missing_document_id", "Export has no document_id."))

    pages = payload.get("pages")
    checks["pages_present"] = isinstance(pages, list) and len(pages) > 0
    if not checks["pages_present"]:
        issues.append(IntegrityIssue("missing_pages", "Export contains no result pages."))
    else:
        for page in pages:
            page_number = page.get("page_number")
            if not isinstance(page_number, int) or page_number < 1:
                issues.append(
                    IntegrityIssue(
                        "invalid_page_number",
                        f"Invalid page number in export: {page_number!r}.",
                    )
                )
            if "blocks" not in page or not isinstance(page["blocks"], list):
                issues.append(
                    IntegrityIssue(
                        "missing_blocks",
                        f"Page {page_number} has no blocks array.",
                    )
                )
            for block in page.get("blocks", []):
                if "text" not in block or "bbox" not in block or "source" not in block:
                    issues.append(
                        IntegrityIssue(
                            "incomplete_block",
                            f"Block in page {page_number} is missing text/bbox/source.",
                        )
                    )
                    break

    checks["engine_recorded"] = bool(payload.get("engine"))
    if not checks["engine_recorded"]:
        issues.append(IntegrityIssue("missing_engine", "Export does not record the OCR engine."))

    return IntegrityReport(ok=not issues, issues=issues, checks=checks)


def verify_ecg_export(payload: dict[str, Any]) -> IntegrityReport:
    """Reject ECG exports that claim leads without real samples."""
    issues: list[IntegrityIssue] = []
    checks: dict[str, bool] = {}
    leads = payload.get("leads")
    checks["leads_present"] = isinstance(leads, list) and len(leads) > 0
    if not checks["leads_present"]:
        issues.append(IntegrityIssue("missing_leads", "ECG export contains no leads."))
    else:
        for lead in leads:
            samples = lead.get("samples")
            if not isinstance(samples, list) or len(samples) == 0:
                issues.append(
                    IntegrityIssue(
                        "empty_samples",
                        f"Lead {lead.get('lead')!r} has no digitised samples.",
                    )
                )
            if not lead.get("amplitude_unit") or not lead.get("time_unit"):
                issues.append(
                    IntegrityIssue(
                        "missing_units",
                        f"Lead {lead.get('lead')!r} does not declare physical units.",
                    )
                )
    checks["calibration_present"] = bool(payload.get("calibration"))
    if not checks["calibration_present"]:
        issues.append(
            IntegrityIssue("missing_calibration", "ECG export has no calibration record.")
        )
    return IntegrityReport(ok=not issues, issues=issues, checks=checks)
