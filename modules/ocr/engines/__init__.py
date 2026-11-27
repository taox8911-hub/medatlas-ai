from __future__ import annotations

from modules.common import EngineUnavailableError
from modules.ocr.engines.base import DisabledEngine, EngineHealth, OCREngine, OCRLine
from modules.ocr.engines.rapidocr_engine import RapidOCREngine

__all__ = [
    "DisabledEngine",
    "EngineHealth",
    "OCREngine",
    "OCRLine",
    "RapidOCREngine",
    "create_engine",
]

_ENGINES: dict[tuple[str, str], OCREngine] = {}


def create_engine(name: str = "rapidocr", device: str = "auto") -> OCREngine:
    """Create an OCR engine. Unknown names fail loudly."""
    key = (name, device)
    if key in _ENGINES:
        return _ENGINES[key]
    if name in {"auto", "rapidocr"}:
        engine: OCREngine = RapidOCREngine(device=device)
    elif name == "disabled":
        engine = DisabledEngine("OCR engine is disabled by configuration.")
    else:
        raise EngineUnavailableError(f"Unknown OCR engine '{name}'. Supported engines: rapidocr.")
    _ENGINES[key] = engine
    return engine
