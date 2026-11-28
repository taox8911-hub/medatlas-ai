# Module Status Matrix

See `PROJECT_STATUS.md` for the authoritative, dated status list. This table is
a quick reference for module boundaries.

| Module | Path | Status | Notes |
| --- | --- | --- | --- |
| OCR | `modules/ocr` | implemented_tested | RapidOCR + PDF text layer; tables/fields partial |
| Document parser | `modules/document_parser` | implemented_tested | PDFium + Pillow; multi-page/multi-frame |
| Table extraction | `modules/table_extraction` | partial | regular grids only |
| Common | `modules/common` | implemented_tested | errors, provenance, text, geometry |
| Medical data | `modules/medical_data` | implemented_tested | source refs + append-only revisions |
| Quality control | `modules/quality_control` | implemented_tested | checksums, page/export integrity |
| ECG | `modules/medical_chart/ecg` | implemented_tested | Full image → 12-lead signal pipeline, API, workstation, JSON/CSV/NPZ; synthetic/clean scans; phone-photo accuracy unverified |
| Temperature chart | `modules/medical_chart/temperature` | implemented_tested | Structured charts: grid/legend/curves/BP/corrections/merge; real scans unverified |
| Medical imaging | `modules/medical_imaging` | implemented_tested | DICOM API, study management, preview, Orthanc/DICOMweb/OHIF, TorchScript 2D inference; no clinical weights bundled |

## Status semantics

- `implemented_tested`: real implementation + automated behavioral tests.
- `implemented_untested`: code exists but was not run in the verified environment.
- `partial`: a working subset with explicit gaps.
- `interface_only`: contracts/primitives exist, end-to-end feature does not.
- `not_implemented`: no implementation.
- `blocked`: requires unavailable hardware/service/credentials.
