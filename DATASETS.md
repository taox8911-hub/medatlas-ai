# Dataset sources and licenses

## Data bundled with this repository

**None.** MedAtlas AI does not ship patient data, public datasets or sample
medical images.

Test fixtures are generated at test time:

| Fixture | Generation | License of generated data |
| --- | --- | --- |
| Synthetic text PDF | ReportLab, generated in tests | Covered by project test code |
| Synthetic OCR image | PIL with system font text | Synthetic |
| Synthetic ECG signal | NumPy/ SciPy generated Gaussian beats | Synthetic |
| Synthetic DICOM object | pydicom dataset with generated UIDs | Synthetic |
| Synthetic table blocks | Hand-written coordinates | Synthetic |

No real patient data is used in tests, screenshots or documentation.

## Planned public datasets

Before using a dataset, record:

- dataset name, version, source URL;
- license and redistribution terms;
- whether commercial use is allowed;
- de-identification status;
- citation requirement;
- local storage location (never commit raw data).

Candidate evaluation areas (licenses must be verified before use):

| Area | Dataset type | Status |
| --- | --- | --- |
| OCR / document understanding | Public document benchmarks with permissive licenses | Not selected |
| Table structure | Public table benchmarks (check weights/dataset licenses) | Not selected |
| ECG digitisation | Licensed ECG image sets or synthetic paper renderings | Not selected |
| Temperature charts | Synthetic charts or licensed public examples | Not selected |
| Medical imaging | Public DICOM collections with research licenses | Not selected |

## Rules

1. Never commit real patient data.
2. Do not use datasets whose license forbids redistribution for tests without
   an accepted data-use agreement.
3. Report metrics only on data you can legally use; distinguish image
   digitisation error from downstream signal/measurement error.
4. Add the dataset to this file **before** writing code that depends on it.
