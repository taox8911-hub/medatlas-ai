"""Unified OCR engine interface (Adapter pattern)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from modules.common import EngineUnavailableError


@dataclass
class OCRLine:
    text: str
    bbox: list[float]  # axis-aligned [x0, y0, x1, y1]
    confidence: float | None
    polygon: list[list[float]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class EngineHealth:
    available: bool
    engine: str
    version: str | None
    device: str
    details: dict[str, Any] = field(default_factory=dict)


class OCREngine(ABC):
    """All OCR engines must implement this contract.

    ``detect`` returns axis-aligned boxes, ``recognize`` returns text for
    supplied boxes and ``extract`` runs the full pipeline.  ``health_check``
    must report real local capabilities, never a hard-coded success.
    """

    name: str
    version: str | None = None
    device: str = "cpu"

    @abstractmethod
    def detect(self, image: bytes) -> list[list[float]]:
        raise NotImplementedError

    @abstractmethod
    def recognize(self, image: bytes, boxes: list[list[float]]) -> list[OCRLine]:
        raise NotImplementedError

    @abstractmethod
    def extract(self, image: bytes) -> list[OCRLine]:
        raise NotImplementedError

    @abstractmethod
    def health_check(self) -> EngineHealth:
        raise NotImplementedError


class DisabledEngine(OCREngine):
    """Engine placeholder that fails loudly instead of returning empty results."""

    name = "disabled"
    version = None
    device = "none"

    def __init__(self, reason: str) -> None:
        self.reason = reason

    def _raise(self) -> None:
        raise EngineUnavailableError(self.reason)

    def detect(self, image: bytes) -> list[list[float]]:
        self._raise()

    def recognize(self, image: bytes, boxes: list[list[float]]) -> list[OCRLine]:
        self._raise()

    def extract(self, image: bytes) -> list[OCRLine]:
        self._raise()

    def health_check(self) -> EngineHealth:
        return EngineHealth(
            available=False,
            engine=self.name,
            version=None,
            device=self.device,
            details={"reason": self.reason},
        )
