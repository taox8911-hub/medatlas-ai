# ECG Module

Path: `modules/medical_chart/ecg/`

## Current status: Phase 3 MVP implemented and tested on synthetic/clean scans

The platform now digitises a standard 12-lead ECG image into time/mV signals with
a traceable pipeline. It does **not** claim clinical accuracy on arbitrary phone
photos.

## Pipeline

1. **Decode and quality metrics** — resolution, Laplacian blur variance, contrast.
2. **Perspective correction** — largest light-paper quadrilateral is detected and
   warped; full-frame scans are marked `full_frame`. If no reliable boundary is
   found, the pipeline continues with a warning or fails when
   `allow_uncorrected=false`.
3. **Grid detection** — pink/red colour mask, row/column projections, peak
   spacing and confidence. Spacing outside a plausible range or low confidence
   fails unless the operator supplies `small_grid_px`.
4. **Calibration** — paper speed and gain must be supplied explicitly or parsed
   from printed metadata (`25 mm/s`, `10 mm/mV`). The system never guesses from
   image dimensions. Calibration confidence combines grid confidence with the
   measurement source.
5. **Lead segmentation** — RapidOCR reads labels; `aVR/aVL/aVF/V1–V6` anchors are
   mapped to the common 3×4 layout, and missing `I/II/III` labels are assigned by
   layout with `inferred=true` and a warning. If fewer than 7 anchors are found,
   the task fails rather than mixing leads.
6. **Trace extraction** — within each lead region, dark (non-grid) pixels are
   selected per column, preserving the largest deflection from the baseline;
   short gaps are interpolated and coverage/longest-gap metrics are stored.
7. **Signal conversion** — pixels → seconds/mV using the measured small grid,
   paper speed and gain; resampled to 500 Hz; zero-phase 0.5–40 Hz band-pass and
   50 Hz notch; raw samples are retained separately.
8. **Measurements** — R peaks on lead II (or the first available lead), RR
   intervals, median heart rate and SDNN. The algorithm and parameters are
   stored; any OCR-reported heart rate is stored separately as
   `ocr_heart_rate_bpm`.
9. **Workstation/export** — API task, ECharts waveform view with R markers,
   original-image comparison and JSON/CSV/NPZ export.

## Data contract

`ECGRecord` contains calibration, paper speed/gain, per-lead processed and raw
samples, sampling rate, physical units, source bbox, quality metrics, layout
provenance, measurements and algorithm version. `GET /api/v1/ecg/{id}` returns
the full report; exports preserve calibration and provenance.

## Verified behavior

- Synthetic 12-lead image with 8 px small grid, 25 mm/s, 10 mm/mV, 75 bpm;
- 12/12 leads extracted; HR 75 bpm within 4 bpm;
- `I/II/III` labels were not OCR-readable and were correctly flagged as inferred;
- Docker Celery `ecg-worker` completed in ~4 s on CPU;
- Unit and API tests cover calibration, grid detection, label/layout, extraction,
  measurements, exports and audit logs.

## Not implemented / limitations

- Real phone-photo accuracy, severe perspective/lighting and non-colour grids are
  not validated.
- Non-standard layouts and rhythm strips are not auto-mapped.
- Overlapping traces, annotations and calibration pulses inside a lead region can
  still corrupt extraction.
- WFDB export, manual lead-region editing and multi-page ECG merging are pending.
- No clinical accuracy claim; all outputs require professional review.

## Tests

- `tests/unit/test_ecg.py` (calibration, grid, full synthetic pipeline)
- `backend/tests/test_ecg_api.py` (upload → Celery/local task → export → audit)
