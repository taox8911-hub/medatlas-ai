# ECG worker

The `ecg-worker` consumes the Celery `ecg` queue (`medatlas.ecg`) and runs the
real ECG image pipeline: quality/perspective checks, grid calibration, lead-label
OCR, trace extraction, filtering and R-peak/heart-rate measurement.

It writes an ECG record and exports JSON/CSV/NPZ. Validation is on synthetic
clean 12-lead scans; real phone photos and non-standard layouts are not
accuracy-validated. See `modules/medical_chart/ecg/` and
[`PROJECT_STATUS.md`](../../PROJECT_STATUS.md).
