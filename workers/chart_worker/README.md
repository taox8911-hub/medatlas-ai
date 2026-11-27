# Chart worker (pipeline not implemented)

The chart queue is defined (`medatlas.chart`) and the `chart-worker` service is
part of the CPU Compose topology, but temperature/vital-sign chart recognition is
not implemented in this release.

Axis calibration helpers and data contracts exist in
`modules/medical_chart/temperature/`. The Celery task raises an explicit error
instead of returning fabricated temperature points or curves.
