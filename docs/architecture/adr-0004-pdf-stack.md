# ADR-0004: Permissive PDF stack (pypdfium2 instead of PyMuPDF)

- **Status:** Accepted
- **Date:** 2026-11-27

## Context

PyMuPDF is ergonomic for PDF rendering/text extraction but is licensed under
AGPL-3.0 (or a commercial license). The project is distributed under
Apache-2.0; linking AGPL code creates a licensing conflict for downstream users.

## Decision

Use **pypdfium2** (BSD-3-Clause OR Apache-2.0, PDFium BSD-3-Clause) for page
rendering and text/character extraction. Build line blocks from PDFium character
boxes and convert them to pixel coordinates.

## Consequences

- Runtime stack remains compatible with Apache-2.0 distribution.
- Text extraction requires our own line grouping (newline + vertical-center
  logic) rather than a high-level API.
- Rotated PDF pages skip the text layer and use OCR to avoid misaligned boxes.
- ReportLab (BSD-3-Clause) is a test-only dependency for generating synthetic
  PDF fixtures.
