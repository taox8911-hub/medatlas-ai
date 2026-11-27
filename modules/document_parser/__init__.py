"""Document loading, validation and page rendering.

PDF support uses pypdfium2/PDFium (BSD-3-Clause / Apache-2.0 compatible) rather
than AGPL-licensed PDF libraries, keeping the distributed stack compatible with
the project's Apache-2.0 license.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path
from statistics import median
from typing import Any

import pypdfium2 as pdfium
from PIL import Image, ImageOps, ImageSequence

from modules.common import CorruptInputError, UnsupportedInputError

SUPPORTED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}
SUPPORTED_EXTENSIONS = SUPPORTED_IMAGE_EXTENSIONS | {".pdf"}

# Guard against decompression bombs from untrusted uploads.
Image.MAX_IMAGE_PIXELS = 80_000_000
MAX_PDF_PAGES = 200


@dataclass
class ParsedPage:
    page_number: int
    width: int
    height: int
    image_png: bytes
    has_text_layer: bool
    render_dpi: int
    text_blocks: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class ParsedDocument:
    page_count: int
    pages: list[ParsedPage]
    document_type: str
    warnings: list[str] = field(default_factory=list)
    source_format: str = "unknown"


def detect_document_type(filename: str) -> str:
    lowered = filename.lower()
    rules = [
        ("ecg", ("ecg", "ekg", "心电图")),
        ("temperature_chart", ("temperature", "vitals", "体温", "体温单")),
        ("lab_report", ("lab", "化验", "检验", "生化", "血常规")),
        ("discharge_summary", ("discharge", "出院", "小结")),
        ("imaging_report", ("ct", "mri", "影像", "放射", "超声")),
    ]
    for doc_type, keywords in rules:
        if any(keyword in lowered for keyword in keywords):
            return doc_type
    return "other"


def validate_filename(filename: str) -> str:
    if not filename or not filename.strip():
        raise UnsupportedInputError("A filename is required.")
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise UnsupportedInputError(
            f"Unsupported file type '{suffix or '(none)'}'. "
            f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}."
        )
    return suffix


def load_document(
    data: bytes,
    filename: str,
    *,
    render_dpi: int = 200,
    max_pixels: int = 40_000_000,
) -> ParsedDocument:
    """Validate bytes and render every page to an image.

    PDFs with an embedded text layer keep their extracted text blocks (with
    page coordinates) so that the OCR stage can use the digital text directly
    instead of re-recognising it.
    """
    suffix = validate_filename(filename)
    if not data:
        raise CorruptInputError("Uploaded file is empty.")
    if suffix == ".pdf":
        if not data.lstrip()[:5].startswith(b"%PDF"):
            raise CorruptInputError("File extension is .pdf but the content is not a PDF.")
        return _load_pdf(data, filename, render_dpi=render_dpi, max_pixels=max_pixels)
    return _load_image(data, filename, suffix, render_dpi=render_dpi, max_pixels=max_pixels)


def _load_pdf(data: bytes, filename: str, *, render_dpi: int, max_pixels: int) -> ParsedDocument:
    try:
        pdf = pdfium.PdfDocument(data)
    except Exception as exc:
        raise CorruptInputError(
            "The PDF could not be opened. It may be corrupted or password-protected."
        ) from exc

    page_count = len(pdf)
    if page_count == 0:
        pdf.close()
        raise CorruptInputError("The PDF contains no pages.")
    if page_count > MAX_PDF_PAGES:
        pdf.close()
        raise UnsupportedInputError(f"PDFs with more than {MAX_PDF_PAGES} pages are not supported.")

    pages: list[ParsedPage] = []
    warnings: list[str] = []
    scale = render_dpi / 72.0
    try:
        for index in range(page_count):
            page = pdf[index]
            rotation = int(page.get_rotation())
            bitmap = page.render(scale=scale)
            image = bitmap.to_pil().convert("RGB")
            width, height = image.size
            if width * height > max_pixels:
                raise UnsupportedInputError(
                    f"Page {index + 1} renders to {width}x{height} pixels, "
                    f"exceeding the safety limit of {max_pixels}."
                )
            buffer = BytesIO()
            image.save(buffer, format="PNG")
            text_blocks: list[dict[str, Any]] = []
            if rotation % 360 == 0:
                text_blocks = _pdf_text_blocks(page, width, height, scale)
            elif rotation % 360 != 0:
                warnings.append(
                    f"Page {index + 1} is rotated ({rotation}°); OCR is used instead of "
                    "the text layer to avoid misaligned coordinates."
                )
            has_text = sum(len(block["text"]) for block in text_blocks) >= 20
            pages.append(
                ParsedPage(
                    page_number=index + 1,
                    width=width,
                    height=height,
                    image_png=buffer.getvalue(),
                    has_text_layer=has_text,
                    render_dpi=render_dpi,
                    text_blocks=text_blocks if has_text else [],
                )
            )
    finally:
        pdf.close()

    return ParsedDocument(
        page_count=len(pages),
        pages=pages,
        document_type=detect_document_type(filename),
        warnings=warnings,
        source_format="pdf",
    )


def _pdf_text_blocks(
    page: pdfium.PdfPage, width: int, height: int, scale: float
) -> list[dict[str, Any]]:
    """Extract text lines and axis-aligned pixel boxes from the PDF text layer."""
    try:
        textpage = page.get_textpage()
    except Exception:  # pragma: no cover - depends on PDFium internals
        return []

    lines: list[dict[str, Any]] = []
    current_chars: list[str] = []
    current_boxes: list[list[float]] = []
    current_centers: list[float] = []

    def flush() -> None:
        text = "".join(current_chars).strip()
        if text and current_boxes:
            bbox = [
                min(box[0] for box in current_boxes),
                min(box[1] for box in current_boxes),
                max(box[2] for box in current_boxes),
                max(box[3] for box in current_boxes),
            ]
            lines.append(
                {
                    "text": text,
                    "bbox": [round(value, 2) for value in bbox],
                    "confidence": 1.0,
                    "font_size": round(max(1.0, bbox[3] - bbox[1]) * 0.8, 2),
                    "extraction_method": "pdf_text_layer",
                }
            )
        current_chars.clear()
        current_boxes.clear()
        current_centers.clear()

    try:
        char_count = textpage.count_chars()
        for index in range(char_count):
            char = textpage.get_text_range(index, 1)
            if char in {"\r", "\n"}:
                flush()
                continue
            left, bottom, right, top = textpage.get_charbox(index)
            height_px = max(0.0, (top - bottom) * scale)
            center = (top + bottom) / 2 * scale
            if current_centers and height_px > 0.5:
                baseline = median([c for c in current_centers if c > 0] or [center])
                line_height = max(1.0, median([max(1.0, b[3] - b[1]) for b in current_boxes]))
                if abs(center - baseline) > line_height * 0.7:
                    flush()
            if char == " " and height_px <= 0.5:
                current_chars.append(char)
                continue
            current_chars.append(char)
            if height_px > 0.5:
                x0 = left * scale
                x1 = right * scale
                y0 = (page.get_height() - top) * scale
                y1 = (page.get_height() - bottom) * scale
                current_boxes.append([x0, y0, x1, y1])
                current_centers.append(center)
        flush()
    finally:
        textpage.close()

    lines.sort(key=lambda block: (block["bbox"][1], block["bbox"][0]))
    return lines


def _load_image(
    data: bytes, filename: str, suffix: str, *, render_dpi: int, max_pixels: int
) -> ParsedDocument:
    try:
        image = Image.open(BytesIO(data))
        image.load()
    except Exception as exc:
        raise CorruptInputError("The image could not be decoded.") from exc

    if getattr(image, "n_frames", 1) > 50:
        raise UnsupportedInputError("Multi-frame TIFFs with more than 50 frames are not supported.")

    pages: list[ParsedPage] = []
    warnings: list[str] = []
    try:
        frames = ImageSequence.Iterator(image) if getattr(image, "n_frames", 1) > 1 else [image]
        for index, frame in enumerate(frames):
            frame = ImageOps.exif_transpose(frame)
            if frame.width * frame.height > max_pixels:
                raise UnsupportedInputError(
                    f"Image is {frame.width}x{frame.height} pixels, exceeding the "
                    f"safety limit of {max_pixels}."
                )
            rgb = frame.convert("RGB")
            buffer = BytesIO()
            rgb.save(buffer, format="PNG", optimize=False)
            pages.append(
                ParsedPage(
                    page_number=index + 1,
                    width=rgb.width,
                    height=rgb.height,
                    image_png=buffer.getvalue(),
                    has_text_layer=False,
                    render_dpi=0,
                    text_blocks=[],
                )
            )
            if getattr(image, "n_frames", 1) > 1:
                warnings.append(f"Multi-frame TIFF: frame {index + 1} treated as page {index + 1}.")
    finally:
        image.close()

    return ParsedDocument(
        page_count=len(pages),
        pages=pages,
        document_type=detect_document_type(filename),
        warnings=warnings,
        source_format=suffix.lstrip("."),
    )
