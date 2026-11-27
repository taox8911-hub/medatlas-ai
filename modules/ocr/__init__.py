"""MedAtlas OCR module.

Public entry points:
    create_engine(...)     - build a real OCR engine adapter
    process_pages(...)     - run OCR / text-layer extraction per page
    extract_tables(...)    - layout-based table recovery
"""

from modules.ocr.engines import OCREngine, OCRLine, RapidOCREngine, create_engine
from modules.ocr.pipeline import (
    OCR_ALGORITHM_VERSION,
    OCRPageInput,
    OCRPageOutput,
    extract_candidate_fields,
    process_page,
    process_pages,
)

__all__ = [
    "OCR_ALGORITHM_VERSION",
    "OCREngine",
    "OCRLine",
    "OCRPageInput",
    "OCRPageOutput",
    "RapidOCREngine",
    "create_engine",
    "extract_candidate_fields",
    "process_page",
    "process_pages",
]
