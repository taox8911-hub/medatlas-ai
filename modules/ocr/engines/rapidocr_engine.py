"""RapidOCR (PP-OCR ONNX) adapter.

The adapter is intentionally version-aware: ``rapidocr-onnxruntime`` 1.4.x is
the verified implementation.  PaddleOCR has a different API and is not assumed
to be interchangeable.
"""

from __future__ import annotations

import importlib.metadata
from typing import Any

from modules.common import EngineUnavailableError
from modules.common.geometry import iou
from modules.ocr.engines.base import EngineHealth, OCREngine, OCRLine


def _onnxruntime_providers() -> list[str]:
    try:
        import onnxruntime as ort

        return list(ort.get_available_providers())
    except Exception:  # pragma: no cover - optional dependency
        return []


def _axis_aligned(polygon: list[list[float]]) -> list[float]:
    xs = [float(p[0]) for p in polygon]
    ys = [float(p[1]) for p in polygon]
    return [min(xs), min(ys), max(xs), max(ys)]


class RapidOCREngine(OCREngine):
    name = "rapidocr"
    device = "cpu"

    def __init__(self, device: str = "auto") -> None:
        self._engine: Any | None = None
        self._requested_device = device
        self.session_providers: dict[str, list[str]] = {}
        providers = _onnxruntime_providers()
        cuda_available = "CUDAExecutionProvider" in providers
        if device == "cuda" and not cuda_available:
            raise EngineUnavailableError(
                "CUDA was requested for OCR, but onnxruntime has no CUDAExecutionProvider. "
                "Install onnxruntime-gpu with a matching CUDA runtime, or use CPU mode. "
                f"Available providers: {providers}."
            )
        self.device = (
            "cuda" if (device == "cuda" or (device == "auto" and cuda_available)) else "cpu"
        )
        try:
            self.version = importlib.metadata.version("rapidocr-onnxruntime")
        except importlib.metadata.PackageNotFoundError:  # pragma: no cover
            self.version = None

    def _refresh_actual_device(self) -> None:
        """Read the providers ONNX Runtime actually selected for each model."""
        if self._engine is None:
            return
        sessions = {
            "detection": getattr(getattr(self._engine, "text_det", None), "infer", None),
            "classification": getattr(getattr(self._engine, "text_cls", None), "infer", None),
            "recognition": getattr(getattr(self._engine, "text_rec", None), "infer", None),
        }
        actual: dict[str, list[str]] = {}
        for key, infer in sessions.items():
            session = getattr(infer, "session", None)
            if session is not None:
                actual[key] = list(session.get_providers())
        self.session_providers = actual
        detection = actual.get("detection") or actual.get("recognition") or []
        actual_device = "cuda" if detection and detection[0] == "CUDAExecutionProvider" else "cpu"
        self.device = actual_device
        if self._requested_device == "cuda" and actual_device != "cuda":
            raise EngineUnavailableError(
                "CUDA was requested but ONNX Runtime fell back to CPU "
                f"(session providers: {actual}). Refusing to report GPU inference. "
                "Check CUDA/cuDNN compatibility for this GPU."
            )

    def _load(self):  # type: ignore[no-untyped-def]
        if self._engine is None:
            try:
                from rapidocr_onnxruntime import RapidOCR
            except ImportError as exc:  # pragma: no cover - dependency guard
                raise EngineUnavailableError(
                    "rapidocr-onnxruntime is not installed. Install backend OCR dependencies."
                ) from exc
            kwargs: dict[str, Any] = {}
            if self.device == "cuda":
                kwargs.update(
                    {
                        "det_use_cuda": True,
                        "cls_use_cuda": True,
                        "rec_use_cuda": True,
                    }
                )
            try:
                engine = RapidOCR(**kwargs)
            except Exception as exc:
                raise EngineUnavailableError(f"RapidOCR failed to initialise: {exc}") from exc
            self._engine = engine
            self._refresh_actual_device()
        return self._engine

    def detect(self, image: bytes) -> list[list[float]]:
        engine = self._load()
        result, _ = engine(image, use_det=True, use_cls=False, use_rec=False)
        if not result:
            return []
        boxes: list[list[float]] = []
        for item in result:
            polygon = item[0] if isinstance(item, list) and item else None
            if not polygon:
                continue
            boxes.append(_axis_aligned(polygon))
        return boxes

    def recognize(self, image: bytes, boxes: list[list[float]]) -> list[OCRLine]:
        # RapidOCR 1.4 runs detection internally for crop recognition; filter
        # the full result against the requested boxes rather than silently
        # returning unrelated lines.
        lines = self.extract(image)
        matched: list[OCRLine] = []
        for line in lines:
            if any(iou(line.bbox, box) >= 0.5 for box in boxes):
                matched.append(line)
        return matched

    def extract(self, image: bytes) -> list[OCRLine]:
        engine = self._load()
        try:
            result, _ = engine(image)
        except Exception as exc:
            raise EngineUnavailableError(f"RapidOCR inference failed: {exc}") from exc
        if not result:
            return []
        lines: list[OCRLine] = []
        for item in result:
            if len(item) < 3:
                continue
            polygon, text, score = item[0], item[1], item[2]
            text = str(text or "").strip()
            if not text or not polygon:
                continue
            lines.append(
                OCRLine(
                    text=text,
                    bbox=_axis_aligned(polygon),
                    confidence=float(score) if score is not None else None,
                    polygon=[[float(p[0]), float(p[1])] for p in polygon],
                    metadata={"engine": self.name, "device": self.device},
                )
            )
        lines.sort(key=lambda line: (line.bbox[1], line.bbox[0]))
        return lines

    def health_check(self) -> EngineHealth:
        providers = _onnxruntime_providers()
        details: dict[str, Any] = {
            "onnxruntime_providers": providers,
            "requested_device": self._requested_device,
            "device": self.device,
            "session_providers": self.session_providers,
            "models": "PP-OCRv4 (bundled ONNX, downloaded with the Python package)",
        }
        try:
            self._load()
            available = True
            details["loaded"] = True
            details["device"] = self.device
            details["session_providers"] = self.session_providers
        except EngineUnavailableError as exc:
            available = False
            details["error"] = str(exc)
            details["device"] = self.device
        return EngineHealth(
            available=available,
            engine=self.name,
            version=self.version,
            device=self.device,
            details=details,
        )
