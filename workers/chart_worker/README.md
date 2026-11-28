# Chart worker

The `chart-worker` consumes the Celery `chart` queue (`medatlas.chart`) and runs
the temperature/vital-sign chart pipeline: grid and legend OCR, axis calibration,
curves, blood-pressure text, timestamp inference and quality scoring.

It supports structured charts and the target 7-day × 6-slot Chinese hospital
layout, with append-only corrections and JSON/CSV export. Validation is on
synthetic/structured charts plus one de-identified sample; generalization is
limited. See `modules/medical_chart/temperature/` and
[`PROJECT_STATUS.md`](../../PROJECT_STATUS.md).
