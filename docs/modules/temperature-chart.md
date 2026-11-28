# Temperature / Vital-Sign Chart Module

Path: `modules/medical_chart/temperature/`

## Current status: Phase 4 MVP implemented and tested on structured synthetic charts

The pipeline recognises a colour vital-sign chart with a visible grid, legend,
printed dates and curves. It does not default the measurement type: if the
legend does not say axillary/oral/rectal/tympanic, the result is `unknown`.

## Pipeline

1. **Chart grid detection** — long vertical/horizontal lines via Canny + Hough,
   clustering, gap filling, chart bounds and confidence.
2. **Text/legend OCR** — dark low-saturation text mask, RapidOCR, legend labels
   matched by keyword; the nearest coloured swatch left of each label defines the
   curve colour.
3. **Measurement type** — `axillary` / `oral` / `rectal` / `tympanic` from the
   temperature legend text; otherwise `unknown` plus a warning.
4. **Axis calibration** — temperature axis attempts OCR of left-side 35–42 labels
   and falls back to configured ranges; pulse/respiration/pain use configured
   ranges. Method and confidence are stored.
5. **Curve extraction** — per-series colour masks sampled at every grid column;
   values converted to °C / bpm / /min / score.
6. **Dates/times** — OCR of printed dates/times mapped to columns. Missing times
   are inferred only when the grid interval is consistent, and are flagged
   `timestamp_inferred=true`; otherwise merge is blocked.
7. **Blood pressure** — `\d+/\d+` OCR text with plausible systolic/diastolic
   ranges, associated to the nearest dated column.
8. **Manual corrections** — append-only DB records (`temperature_corrections`)
   with original/revised value, reviewer and reason. Original report is unchanged.
9. **Cross-page merge** — same-document successful records merged by timestamp;
   duplicate conflicts are warnings, original records retained.

## Data model

`TemperatureRecord` contains:
- `measurement_type`
- `series` (temperature/pulse/respiration/pain points with value, unit,
  column, pixel x/y, timestamp, inferred flag)
- `legend` (label + RGB swatch colour)
- `axis` (method/ranges/grid confidence)
- `timestamps`, `blood_pressure`, `image_quality`, `warnings`, `provenance`.

Corrections are returned separately and applied as an overlay in exports; the
recognised value remains intact.

## API

- `POST /api/v1/documents/{id}/temperature`
- `GET /api/v1/documents/{id}/temperature`
- `GET /api/v1/temperature/{id}`
- `POST/GET /api/v1/temperature/{id}/corrections`
- `POST /api/v1/temperature/merge`
- `GET /api/v1/temperature/{id}/export?format=json|csv`

## Real hospital layout adapter (Phase 4.1)

`modules/medical_chart/temperature/hospital_layout.py` handles the common
7-day × 6-slot Chinese hospital chart:

- 42 time columns (03/07/11/15/19/23), red day separators;
- printed admission date + day/time headers → timestamps;
- three left axes detected by OCR label position/value ranges: respiration,
  pulse, temperature; pain axis below the plot;
- bottom symbol legend; curves by colour and y-range (blue temperature X,
  red pulse, black respiration, blue pain P);
- blood-pressure table row extracted from `sys/dia` text; only the date is
  associated because each cell may hold two readings;
- temperature measurement type is inferred by matching the curve marker shape to
  legend symbol templates; if ambiguous it remains `unknown` and the API accepts
  `measurement_type_override` (axillary/oral/rectal/tympanic).

The generic structured-chart parser is attempted first; the hospital adapter is
used as a fallback. Unknown or incompatible layouts fail explicitly.

## Verified behavior

Synthetic structured chart (13 columns, 8 temperature rows, English/Chinese
legend support):

- measurement type `axillary`;
- temperature points within 0.2 °C, pulse within 2 bpm, respiration within 1.5,
  pain within 0.4;
- 2 blood-pressure readings with timestamps;
- 2-page TIFF merge produced 25 sorted points with one overlapping timestamp;
- corrections and exports verified through the API;
- one de-identified target-hospital chart produced 42 time columns, four curves
  and 14 blood-pressure readings; marker-shape type inference was ambiguous, so
  the API accepted a manual axillary confirmation.

## Not implemented / limitations

- One target-hospital sample is validated; other hospitals, rotated scans and
  handwriting are not.
- Pulse and heart-rate share the red curve and are not separated.
- Pain glyphs sit above the axis baseline; values can carry a small offset.
- Blood pressure is associated to the date, not the exact time of day.
- No clinical accuracy claim.
- Multi-level headers, temperature measurement symbols that differ from legend
  text, and cross-week duplicate resolution need more work.
- Merge currently requires records from the same document; cross-document merge
  needs patient-level consent/identity rules.
- The frontend supports corrections and same-document merge, but no point dragging
  on the image.

## Tests

- `tests/unit/test_temperature.py`
- `backend/tests/test_temperature_api.py` (real pipeline, corrections, merge, export)
