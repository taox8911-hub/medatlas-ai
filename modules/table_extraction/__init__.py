"""Layout-heuristic table extraction.

This module is deliberately conservative: it only emits a table when text
blocks form at least two rows with a consistent number of columns.  Results
carry the source block ids so that each cell remains traceable to OCR output.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from statistics import median
from typing import Any


@dataclass
class TableCell:
    row: int
    col: int
    text: str
    bbox: list[float]
    block_ids: list[str] = field(default_factory=list)
    rowspan: int = 1
    colspan: int = 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "row": self.row,
            "col": self.col,
            "text": self.text,
            "bbox": self.bbox,
            "block_ids": self.block_ids,
            "rowspan": self.rowspan,
            "colspan": self.colspan,
        }


@dataclass
class ExtractedTable:
    table_id: str
    bbox: list[float]
    rows: int
    cols: int
    cells: list[TableCell]
    method: str = "layout_clustering_v1"
    confidence: float = 0.5

    def to_dict(self) -> dict[str, Any]:
        return {
            "table_id": self.table_id,
            "bbox": self.bbox,
            "rows": self.rows,
            "cols": self.cols,
            "cells": [cell.to_dict() for cell in self.cells],
            "method": self.method,
            "confidence": self.confidence,
        }


def _row_groups(blocks: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    if not blocks:
        return []
    heights = [
        max(1.0, float(b["bbox"][3]) - float(b["bbox"][1]))
        for b in blocks
        if len(b.get("bbox", [])) == 4
    ]
    tolerance = max(4.0, (median(heights) if heights else 12.0) * 0.6)
    ordered = sorted(blocks, key=lambda b: (b["bbox"][1], b["bbox"][0]))
    rows: list[list[dict[str, Any]]] = []
    for block in ordered:
        cy = (float(block["bbox"][1]) + float(block["bbox"][3])) / 2
        if rows:
            last = rows[-1]
            last_cy = sum((float(b["bbox"][1]) + float(b["bbox"][3])) / 2 for b in last) / len(last)
            if abs(cy - last_cy) <= tolerance:
                last.append(block)
                continue
        rows.append([block])
    return rows


def extract_tables(
    blocks: list[dict[str, Any]],
    *,
    table_id_prefix: str = "table",
    min_rows: int = 2,
    min_cols: int = 2,
) -> list[ExtractedTable]:
    """Group text blocks into simple grid tables.

    The algorithm does not claim merged-cell or borderless-table accuracy; it
    recovers regular row/column layouts and records a low confidence so that
    the UI can request human review.
    """
    candidates = [
        b
        for b in blocks
        if b.get("type", "text") == "text"
        and len(b.get("bbox", [])) == 4
        and str(b.get("text", "")).strip()
    ]
    rows = _row_groups(candidates)
    if len(rows) < min_rows:
        return []

    counted = [len(row) for row in rows]
    col_counts = {count: counted.count(count) for count in set(counted)}
    dominant_cols = max(col_counts, key=lambda count: (col_counts[count], count))
    if dominant_cols < min_cols:
        return []
    consistent_rows = [row for row in rows if len(row) == dominant_cols]
    if len(consistent_rows) < min_rows:
        return []
    if len(consistent_rows) / len(rows) < 0.6:
        return []

    consistent_rows.sort(key=lambda row: (row[0]["bbox"][1], row[0]["bbox"][0]))
    column_x: list[float] = []
    for index in range(dominant_cols):
        column_x.append(median(float(row[index]["bbox"][0]) for row in consistent_rows))

    def nearest_column(x0: float) -> int:
        return min(range(dominant_cols), key=lambda i: abs(column_x[i] - x0))

    tables: list[ExtractedTable] = []
    cells: list[TableCell] = []
    xs: list[float] = []
    ys: list[float] = []
    for row_index, row in enumerate(consistent_rows):
        for block in sorted(row, key=lambda b: float(b["bbox"][0])):
            col_index = nearest_column(float(block["bbox"][0]))
            bbox = [float(v) for v in block["bbox"]]
            cells.append(
                TableCell(
                    row=row_index,
                    col=col_index,
                    text=str(block["text"]),
                    bbox=bbox,
                    block_ids=[str(block.get("block_id", ""))],
                )
            )
            xs.extend([bbox[0], bbox[2]])
            ys.extend([bbox[1], bbox[3]])

    if not cells:
        return []
    table = ExtractedTable(
        table_id=f"{table_id_prefix}-1",
        bbox=[min(xs), min(ys), max(xs), max(ys)],
        rows=len(consistent_rows),
        cols=dominant_cols,
        cells=cells,
        confidence=round(min(0.85, 0.45 + 0.02 * len(consistent_rows)), 3),
    )
    tables.append(table)
    return tables
