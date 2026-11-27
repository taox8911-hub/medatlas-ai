# Model sources and licenses

Code license ≠ model license. This file records every model that ships with or
is planned for MedAtlas AI.

## Bundled / verified

| Model | Task | Version | Distribution | License | Source |
| --- | --- | --- | --- | --- | --- |
| RapidOCR PP-OCRv4 (det + cls + rec ONNX) | OCR | rapidocr-onnxruntime 1.4.4 | Bundled inside the Python wheel; no startup download | Apache-2.0 (verify upstream PP-OCRv4 model card before redistribution) | https://github.com/RapidAI/RapidOCR |

Notes:

- The RapidOCR package is Apache-2.0. Upstream PaddleOCR is Apache-2.0, but model
  weights and training data may have separate terms. Review the model card
  before redistributing weights independently of the package.
- Weights are never downloaded automatically at API/worker startup.

## Planned (not included)

| Model family | Task | Status | License review required |
| --- | --- | --- | --- |
| Table structure model (e.g. Table Transformer / PubTables-1M) | Table detection/structure | Not integrated | Yes — dataset and weights licenses differ |
| MONAI medical imaging segmentation models | CT/MRI segmentation | Not integrated; no weights | Yes — each model card |
| ECG digitisation / lead segmentation model | ECG image → signal | Not selected | Yes |
| Medical NER model | Field extraction | Not selected | Yes |

## Rules for adding a model

1. Add a manifest under `models/manifests/<name>.json` with name, task, version,
   source URL, license, checksum and target directory.
2. Do not download weights at startup. Use `scripts/download_models.py` with an
   explicit model name and license acceptance.
3. Record the license in this file and in `THIRD_PARTY_DEPENDENCIES.md`.
4. Never claim clinical accuracy without evaluation on data you are allowed to
   use, with reported metrics and limitations.
