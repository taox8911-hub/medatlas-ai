# Temperature / Vital-Sign Chart Module

Path: `modules/medical_chart/temperature/`

## Current status: contract + axis helper only

`analyze_temperature_chart()` raises `ModuleNotImplementedError`. The platform
does not return fabricated temperature points, curves or measurement types.

Implemented:

- `AxisCalibration`: two-point linear pixel ↔ value conversion with validation.
- Result data contract for temperature, pulse, respiration, blood pressure and
  pain points, with measurement types including `unknown`.
- `MEASUREMENT_TYPES = ("axillary", "oral", "rectal", "tympanic", "unknown")`.

## Planned pipeline

1. Detect chart region, grid and axes.
2. Detect date/time columns and legend.
3. Determine measurement type from legend, symbols, colour or layout semantics.
   If uncertain, set `measurement_type = unknown` — never default to axillary.
4. Extract point positions per curve, connect points and map to real values.
5. Associate points with dates, merge cross-page/跨周 data.
6. Flag outliers and low-confidence points.
7. Human review and export.

## Rules

- Output must include original image coordinates and derived values.
- Temperature, pulse and respiration curves must not be mixed.
- OCR text can be used as supporting evidence but is not the curve itself.
- No data is generated until the corresponding algorithm exists and is tested.
