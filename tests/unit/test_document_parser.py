from __future__ import annotations

from io import BytesIO

import pytest
from PIL import Image

from modules.common import CorruptInputError, UnsupportedInputError
from modules.document_parser import load_document


def make_pdf() -> bytes:
    from reportlab.pdfgen import canvas

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=(612, 792))
    for index in range(2):
        pdf.setFont("Helvetica", 12)
        pdf.drawString(72, 692, f"Generated page {index + 1}")
        pdf.drawString(72, 662, "Patient Name: Test")
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def test_pdf_pages_and_text_layer() -> None:
    parsed = load_document(make_pdf(), "report.pdf", render_dpi=120)
    assert parsed.page_count == 2
    assert parsed.source_format == "pdf"
    assert all(page.has_text_layer for page in parsed.pages)
    assert parsed.pages[0].text_blocks
    assert "Generated page 1" in " ".join(b["text"] for b in parsed.pages[0].text_blocks)
    assert parsed.pages[0].image_png.startswith(b"\x89PNG")
    assert parsed.pages[1].page_number == 2


def test_multipage_tiff_is_preserved() -> None:
    frames = [Image.new("RGB", (120, 80), "white") for _ in range(3)]
    buffer = BytesIO()
    frames[0].save(buffer, format="TIFF", save_all=True, append_images=frames[1:])
    parsed = load_document(buffer.getvalue(), "scan.tiff")
    assert parsed.page_count == 3
    assert [p.page_number for p in parsed.pages] == [1, 2, 3]
    assert parsed.pages[1].image_png.startswith(b"\x89PNG")


def test_pdf_without_text_layer_is_marked_for_ocr() -> None:
    buffer = BytesIO()
    Image.new("RGB", (200, 200), "white").save(buffer, format="PNG")
    parsed = load_document(buffer.getvalue(), "blank.png")
    assert parsed.pages[0].has_text_layer is False


def test_rejects_non_pdf_bytes() -> None:
    with pytest.raises(CorruptInputError):
        load_document(b"not a pdf", "fake.pdf")


def test_rejects_unknown_extension() -> None:
    with pytest.raises(UnsupportedInputError):
        load_document(b"data", "notes.docx")


def test_rejects_empty_file() -> None:
    with pytest.raises(CorruptInputError):
        load_document(b"", "empty.png")


def test_rejects_corrupt_image() -> None:
    with pytest.raises(CorruptInputError):
        load_document(b"\x89PNG\r\n\x1a\nbroken", "broken.png")
