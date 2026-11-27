"""Shared primitives for the MedAtlas AI analysis modules."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


class MedAtlasModuleError(RuntimeError):
    """Base error for analysis modules. Messages are safe to show to users."""


class UnsupportedInputError(MedAtlasModuleError):
    pass


class CorruptInputError(MedAtlasModuleError):
    pass


class EngineUnavailableError(MedAtlasModuleError):
    pass


class QualityInsufficientError(MedAtlasModuleError):
    pass


class ModuleNotImplementedError(MedAtlasModuleError):
    pass


@dataclass
class Provenance:
    source_file: str | None = None
    source_page: int | None = None
    source_region: str | None = None
    engine: str | None = None
    engine_version: str | None = None
    algorithm: str | None = None
    algorithm_version: str | None = None
    parameters: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_file": self.source_file,
            "source_page": self.source_page,
            "source_region": self.source_region,
            "engine": self.engine,
            "engine_version": self.engine_version,
            "algorithm": self.algorithm,
            "algorithm_version": self.algorithm_version,
            "parameters": self.parameters,
            "created_at": self.created_at,
        }
