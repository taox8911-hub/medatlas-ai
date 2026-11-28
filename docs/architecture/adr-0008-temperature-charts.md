# ADR-0008: Temperature chart recognition approach

- **Status:** Accepted
- **Date:** 2026-11-28

## Context

Vital-sign charts combine a grid, dual axes, coloured curves, legend symbols,
printed dates and blood-pressure annotations. Guessing measurement type or
plotting fabricated curves would be unsafe.

## Decision

- Detect the grid from long horizontal/vertical lines and store the bbox,
  columns, rows and confidence.
- Temperature axis: try OCR of left-side labels; otherwise use an **explicit**
  configured range. Pulse/respiration/pain ranges come from the request. The
  method and confidence are always stored.
- Legend colours are sampled from the actual swatch next to OCR-recognised legend
  text; curves are extracted by colour at each detected time column.
- Measurement type is parsed from the legend text; absent/ambiguous labels yield
  `unknown`, never a default.
- Blood pressure is extracted only from plausible `systolic/diastolic` text and
  associated with a dated column.
- Missing printed timestamps are inferred only when the grid interval is
  consistent; points are flagged `timestamp_inferred=true`.
- Corrections are append-only rows; the original report is untouched.
- Cross-page merge requires the same document and successful records; duplicate
  timestamps keep the first value and produce warnings. Merged reports are stored
  as new records with `merged_from` provenance.

## Consequences

- The pipeline is honest about unsupported chart styles and axis uncertainty.
- Structured, colour, grid-based charts are supported; real scans and
  symbol-only legends need further work.
- Configured axis ranges are visible in the API/UI and in the report, so results
  are reproducible.
- Merge semantics need a future patient-level policy for cross-document data.
