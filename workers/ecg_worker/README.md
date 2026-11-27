# ECG worker (pipeline not implemented)

The ECG queue is defined (`medatlas.ecg`) and the `ecg-worker` service is part of
the CPU Compose topology, but the image-to-signal pipeline is not implemented in
this release.

What is implemented and tested: calibration, pixel-to-mV/time digitisation,
filtering, R-peak detection and heart-rate calculation on synthetic signals.

The Celery task explicitly raises `NotImplementedError` rather than returning an
empty waveform or fabricated heart rate. See `modules/medical_chart/ecg/`.
