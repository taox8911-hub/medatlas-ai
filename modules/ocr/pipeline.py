"""OCR orchestration: text-layer extraction, image OCR, tables and fields."""

from __future__ import annotations

import re
import time
import uuid
from dataclasses import dataclass, field
from importlib.metadata import PackageNotFoundError, version
from typing import Any

from modules.common import EngineUnavailableError, QualityInsufficientError
from modules.common.text import normalize_text
from modules.ocr.engines import OCREngine
from modules.table_extraction import extract_tables

OCR_ALGORITHM_VERSION = "1.0.0"

try:
    PDFIUM_ENGINE_VERSION = version("pypdfium2")
except PackageNotFoundError:  # pragma: no cover - dependency guard
    PDFIUM_ENGINE_VERSION = None


@dataclass
class OCRPageInput:
    page_number: int
    width: int
    height: int
    image_bytes: bytes
    has_text_layer: bool = False
    text_blocks: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class OCRPageOutput:
    page_number: int
    width: int
    height: int
    blocks: list[dict[str, Any]]
    raw_text: str
    engine: str
    engine_version: str | None
    text_source: str
    processing_ms: int
    warnings: list[str] = field(default_factory=list)
    result_metadata: dict[str, Any] = field(default_factory=dict)


def _block(
    *,
    page_number: int,
    index: int,
    text: str,
    bbox: list[float],
    confidence: float | None,
    method: str,
    block_type: str = "text",
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    region_id = f"p{page_number}-r{index + 1:04d}"
    return {
        "block_id": str(uuid.uuid4()),
        "type": block_type,
        "text": text,
        "normalized_text": normalize_text(text),
        "bbox": [round(float(v), 2) for v in bbox],
        "confidence": round(float(confidence), 4) if confidence is not None else None,
        "source": {
            "page_number": page_number,
            "region_id": region_id,
            "extraction_method": method,
        },
        "metadata": metadata or {},
    }


def _lines_to_blocks(
    page: OCRPageInput, lines: list[dict[str, Any]], method: str
) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for index, line in enumerate(lines):
        text = str(line.get("text", "")).strip()
        if not text:
            continue
        try:
            bbox = [float(v) for v in line["bbox"]]
        except (KeyError, TypeError, ValueError):
            continue
        blocks.append(
            _block(
                page_number=page.page_number,
                index=index,
                text=text,
                bbox=bbox,
                confidence=line.get("confidence"),
                method=method,
                metadata={
                    key: line[key] for key in ("font_size", "polygon") if line.get(key) is not None
                },
            )
        )
    blocks.sort(key=lambda b: (b["bbox"][1], b["bbox"][0]))
    return blocks


def process_page(
    page: OCRPageInput,
    engine: OCREngine | None,
    *,
    min_text_chars: int = 20,
    include_tables: bool = True,
) -> OCRPageOutput:
    started = time.perf_counter()
    warnings: list[str] = []
    method = "ocr"
    text_source = "ocr"
    engine_name = engine.name if engine else "unavailable"
    engine_version = engine.version if engine else None

    text_layer_chars = sum(len(str(b.get("text", "")).strip()) for b in page.text_blocks)
    if page.has_text_layer and text_layer_chars >= min_text_chars:
        text_source = "pdf_text_layer"
        method = "pdf_text_layer"
        engine_name = "pdfium"
        engine_version = PDFIUM_ENGINE_VERSION
        blocks = _lines_to_blocks(page, page.text_blocks, method)
        if not blocks:
            raise QualityInsufficientError(
                f"Page {page.page_number} reported a text layer but no extractable lines were found."
            )
    else:
        if engine is None:
            raise EngineUnavailableError(
                f"Page {page.page_number} requires image OCR but no engine was provided."
            )
        lines = engine.extract(page.image_bytes)
        blocks = _lines_to_blocks(
            page,
            [
                {
                    "text": line.text,
                    "bbox": line.bbox,
                    "confidence": line.confidence,
                    "polygon": line.polygon,
                }
                for line in lines
            ],
            method=f"ocr:{engine.name}",
        )
        if not blocks:
            warnings.append(
                f"No text was detected on page {page.page_number}. "
                "The page may be blank or the image quality may be insufficient."
            )

    if blocks:
        confidences = [b["confidence"] for b in blocks if b["confidence"] is not None]
        if confidences and (sum(confidences) / len(confidences)) < 0.75:
            warnings.append(
                f"Mean OCR confidence on page {page.page_number} is below 0.75; "
                "human review is recommended."
            )

    tables: list[dict[str, Any]] = []
    if include_tables and blocks:
        extracted = extract_tables(blocks, table_id_prefix=f"p{page.page_number}-table")
        for table in extracted:
            tables.append(table.to_dict())
            blocks.append(
                _block(
                    page_number=page.page_number,
                    index=len(blocks),
                    text="\t".join(str(cell["text"]) for cell in table.to_dict()["cells"]),
                    bbox=table.bbox,
                    confidence=table.confidence,
                    method=table.method,
                    block_type="table",
                    metadata={"table": table.to_dict()},
                )
            )

    raw_text = "\n".join(
        b["text"] for b in blocks if b["type"] == "text" and str(b["text"]).strip()
    )
    elapsed_ms = int((time.perf_counter() - started) * 1000)

    return OCRPageOutput(
        page_number=page.page_number,
        width=page.width,
        height=page.height,
        blocks=blocks,
        raw_text=raw_text,
        engine=engine_name,
        engine_version=engine_version,
        text_source=text_source,
        processing_ms=elapsed_ms,
        warnings=warnings,
        result_metadata={
            "algorithm_version": OCR_ALGORITHM_VERSION,
            "tables": tables,
            "block_count": len(blocks),
            "text_block_count": sum(1 for b in blocks if b["type"] == "text"),
            "candidate_fields": extract_candidate_fields(blocks),
        },
    )


def process_pages(
    pages: list[OCRPageInput],
    engine: OCREngine | None,
    *,
    min_text_chars: int = 20,
    include_tables: bool = True,
) -> list[OCRPageOutput]:
    return [
        process_page(
            page,
            engine,
            min_text_chars=min_text_chars,
            include_tables=include_tables,
        )
        for page in pages
    ]


# ---------------------------------------------------------------------------
# Conservative regex field candidates
# ---------------------------------------------------------------------------
_FIELD_PATTERNS: list[tuple[str, re.Pattern[str], float]] = [
    (
        "patient_name",
        re.compile(r"(?:患者姓名|病人姓名|Patient\s*Name|Name)\s*[:：]\s*([^\s,;:：]{1,40})", re.I),
        0.6,
    ),
    (
        "gender",
        re.compile(r"(?:性别|Gender|Sex)\s*[:：]\s*(男|女|Male|Female|M|F)\b", re.I),
        0.7,
    ),
    (
        "age",
        re.compile(r"(?:年龄|Age)\s*[:：]\s*(\d{1,3})\s*(?:岁|years?|y)?", re.I),
        0.7,
    ),
    (
        "exam_date",
        re.compile(
            r"(?:检查日期|报告日期|日期|Date)\s*[:：]\s*(\d{4}[-/年]\d{1,2}[-/月]\d{1,2}日?)", re.I
        ),
        0.7,
    ),
    (
        "diagnosis_text",
        re.compile(r"(?:临床诊断|诊断|印象|Diagnosis|Impression)\s*[:：]\s*(.{2,120})", re.I),
        0.55,
    ),
    (
        "lab_result",
        re.compile(
            r"([A-Za-z\u4e00-\u9fa5][A-Za-z0-9\u4e00-\u9fa5\- ]{1,30}?)\s+"
            r"(\d+(?:\.\d+)?)\s*([a-zA-Z%/μ×\^0-9\.\-]{0,12})"
        ),
        0.35,
    ),
]


def extract_candidate_fields(blocks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Extract candidate fields with provenance.

    These are *candidates*, not validated clinical facts.  The API and UI must
    present them for human review.
    """
    candidates: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for block in blocks:
        if block.get("type") != "text":
            continue
        text = str(block.get("text", ""))
        for field_name, pattern, confidence in _FIELD_PATTERNS:
            for match in pattern.finditer(text):
                value = match.group(0) if field_name == "lab_result" else match.group(1)
                value = normalize_text(value)
                key = (field_name, value)
                if not value or key in seen:
                    continue
                seen.add(key)
                candidates.append(
                    {
                        "field": field_name,
                        "value": value,
                        "normalized_value": value.upper() if field_name == "gender" else value,
                        "confidence": confidence,
                        "source": {
                            "block_id": block["block_id"],
                            "page_number": block["source"]["page_number"],
                            "region_id": block["source"]["region_id"],
                            "bbox": block["bbox"],
                        },
                        "method": "regex_v1",
                        "review_required": True,
                    }
                )
    return candidates
