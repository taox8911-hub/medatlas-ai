# ADR-0003: OCR engine adapter and RapidOCR choice

- **Status:** Accepted
- **Date:** 2026-11-27

## Context

PaddleOCR is the preferred engine in the project brief, but PaddlePaddle on
Windows/Python 3.10 is heavy and its APIs differ across releases. The first
release must run real OCR in the local verified environment without downloading
large weights at startup.

## Decision

- Define `OCREngine` (`detect`, `recognize`, `extract`, `health_check`).
- Implement `RapidOCREngine` for `rapidocr-onnxruntime==1.4.4` (PP-OCRv4 ONNX
  weights bundled in the wheel).
- Engine selection is explicit; unknown engines raise `EngineUnavailableError`.
- No silent fallback to empty results. If the engine cannot load, the task fails.
- GPU mode requires `CUDAExecutionProvider`; otherwise requesting CUDA fails with
  an actionable message.

## Consequences

- Real CPU OCR works out of the box; no model download on first request.
- PaddleOCR remains a future adapter; the interface is version-aware rather than
  assuming API compatibility.
- RapidOCR `recognize` is implemented by filtering a full extraction against the
  requested boxes (documented adapter behavior for 1.4.x).
