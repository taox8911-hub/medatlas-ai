# Test fixtures

No files are committed here. Fixtures are generated at test time:

- PDF: ReportLab (`backend/tests/conftest.py`, `tests/unit/test_document_parser.py`)
- OCR image: Pillow text rendering
- ECG: NumPy/SciPy synthetic beats
- DICOM: pydicom dataset with generated UIDs

This guarantees tests never depend on real patient data. See `DATASETS.md`.
