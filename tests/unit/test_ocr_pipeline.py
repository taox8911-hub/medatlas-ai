from __future__ import annotations

from modules.ocr.pipeline import OCRPageInput, extract_candidate_fields, process_page
from modules.table_extraction import extract_tables


class FakeEngine:
    name = "fake"
    version = "0.0-test"
    device = "cpu"

    def extract(self, image: bytes):
        from modules.ocr.engines.base import OCRLine

        return [
            OCRLine("Patient Name: Carol", [10, 10, 300, 40], 0.97),
            OCRLine("WBC 6.2 10^9/L", [10, 50, 250, 80], 0.93),
        ]

    def health_check(self):  # pragma: no cover - not used
        raise NotImplementedError


def _page(text_blocks=None, has_text_layer=False) -> OCRPageInput:
    return OCRPageInput(
        page_number=1,
        width=400,
        height=600,
        image_bytes=b"fake",
        has_text_layer=has_text_layer,
        text_blocks=text_blocks or [],
    )


def test_image_ocr_result_has_traceable_blocks() -> None:
    result = process_page(_page(), FakeEngine())
    assert result.text_source == "ocr"
    assert result.engine == "fake"
    assert len(result.blocks) == 2
    block = result.blocks[0]
    assert block["text"] == "Patient Name: Carol"
    assert block["bbox"] == [10.0, 10.0, 300.0, 40.0]
    assert block["confidence"] == 0.97
    assert block["source"]["extraction_method"] == "ocr:fake"
    assert block["source"]["region_id"].startswith("p1-r")
    assert block["normalized_text"] == "Patient Name: Carol"


def test_text_layer_skips_engine() -> None:
    class ExplodingEngine(FakeEngine):
        def extract(self, image: bytes):
            raise AssertionError("OCR engine must not be called for digital text pages")

    blocks = [
        {
            "text": "Digital report line one",
            "bbox": [10, 10, 200, 30],
            "confidence": 1.0,
        },
        {
            "text": "Digital report line two",
            "bbox": [10, 40, 200, 60],
            "confidence": 1.0,
        },
    ]
    result = process_page(_page(blocks, has_text_layer=True), ExplodingEngine())
    assert result.text_source == "pdf_text_layer"
    assert len(result.blocks) == 2
    assert result.blocks[0]["source"]["extraction_method"] == "pdf_text_layer"


def test_candidate_fields_are_marked_for_review() -> None:
    blocks = [
        {
            "block_id": "b1",
            "type": "text",
            "text": "Patient Name: Alice",
            "bbox": [0, 0, 100, 20],
            "source": {"page_number": 1, "region_id": "p1-r1"},
        },
        {
            "block_id": "b2",
            "type": "text",
            "text": "诊断：高血压",
            "bbox": [0, 30, 100, 50],
            "source": {"page_number": 1, "region_id": "p1-r2"},
        },
    ]
    fields = extract_candidate_fields(blocks)
    names = {field["field"] for field in fields}
    assert "patient_name" in names
    assert "diagnosis_text" in names
    assert all(field["review_required"] for field in fields)
    assert all(field["source"]["block_id"] in {"b1", "b2"} for field in fields)


def _block(block_id: str, text: str, x0: float, y0: float, x1: float, y1: float) -> dict:
    return {
        "block_id": block_id,
        "type": "text",
        "text": text,
        "bbox": [x0, y0, x1, y1],
        "confidence": 0.9,
        "source": {"page_number": 1, "region_id": block_id, "extraction_method": "ocr"},
    }


def test_table_extraction_regular_grid() -> None:
    blocks = [
        _block("a", "Item", 10, 10, 90, 30),
        _block("b", "Result", 110, 10, 190, 30),
        _block("c", "WBC", 10, 40, 90, 60),
        _block("d", "6.2", 110, 40, 190, 60),
        _block("e", "RBC", 10, 70, 90, 90),
        _block("f", "4.8", 110, 70, 190, 90),
    ]
    tables = extract_tables(blocks)
    assert len(tables) == 1
    table = tables[0]
    assert table.rows == 3
    assert table.cols == 2
    assert len(table.cells) == 6
    assert {cell.text for cell in table.cells} == {"Item", "Result", "WBC", "6.2", "RBC", "4.8"}
    assert table.confidence < 0.9


def test_table_extraction_ignores_paragraphs() -> None:
    blocks = [
        _block("a", "This is a long paragraph line.", 10, 10, 300, 30),
        _block("b", "It continues on the next line.", 10, 40, 300, 60),
        _block("c", "And ends here.", 10, 70, 300, 90),
    ]
    assert extract_tables(blocks) == []
