"""Medical data contracts and provenance linking."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class SourceRef:
    document_id: str | None = None
    page_number: int | None = None
    region_id: str | None = None
    block_id: str | None = None
    bbox: list[float] | None = None
    ocr_result_id: str | None = None
    algorithm: str | None = None
    algorithm_version: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "document_id": self.document_id,
            "page_number": self.page_number,
            "region_id": self.region_id,
            "block_id": self.block_id,
            "bbox": self.bbox,
            "ocr_result_id": self.ocr_result_id,
            "algorithm": self.algorithm,
            "algorithm_version": self.algorithm_version,
        }


@dataclass
class RevisionRecord:
    field_path: str
    original_value: Any
    revised_value: Any
    revised_by: str
    reason: str | None = None
    revised_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "field_path": self.field_path,
            "original_value": self.original_value,
            "revised_value": self.revised_value,
            "revised_by": self.revised_by,
            "reason": self.reason,
            "revised_at": self.revised_at,
        }


@dataclass
class StructuredField:
    """A confirmed field value with a complete provenance chain.

    ``original_value`` is immutable from the caller's perspective; revisions
    are appended and never replace the original recognition output.
    """

    field_name: str
    value: Any
    source: SourceRef
    confidence: float | None = None
    verified_by: str | None = None
    verified_at: str | None = None
    original_value: Any = None
    revisions: list[RevisionRecord] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.original_value is None and self.value is not None:
            self.original_value = self.value

    def revise(
        self,
        new_value: Any,
        *,
        revised_by: str,
        reason: str | None = None,
    ) -> None:
        self.revisions.append(
            RevisionRecord(
                field_path=self.field_name,
                original_value=self.value,
                revised_value=new_value,
                revised_by=revised_by,
                reason=reason,
            )
        )
        self.value = new_value

    def to_dict(self) -> dict[str, Any]:
        return {
            "field_name": self.field_name,
            "value": self.value,
            "original_value": self.original_value,
            "confidence": self.confidence,
            "source": self.source.to_dict(),
            "verified_by": self.verified_by,
            "verified_at": self.verified_at,
            "revisions": [r.to_dict() for r in self.revisions],
        }
