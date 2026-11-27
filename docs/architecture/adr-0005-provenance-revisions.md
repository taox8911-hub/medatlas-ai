# ADR-0005: Provenance and append-only human revisions

- **Status:** Accepted
- **Date:** 2026-11-27

## Context

Medical documents require traceability. If a reviewer edits OCR text in place,
the original recognition output and model behavior become unauditable.

## Decision

- Store OCR blocks as immutable page JSON in `OCRResult`.
- Store every human edit in `FieldRevision` with original value, revised value,
  reviewer, reason, timestamp, result/block ids and algorithm version.
- Approval/rejection is a state on `ReviewTask` with decider and timestamp.
- Exports include both `text` and `reviewed_text`; the original is never replaced.
- Audit log records revision, decision and export actions.

## Consequences

- Multiple revisions per block are possible; the export overlay uses the latest
  revision for each block.
- UI must fetch the review record to display edited values.
- Search over edited text requires a derived index in a future version.
