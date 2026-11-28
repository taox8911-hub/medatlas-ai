# Model registry and weights

This directory holds model manifests, not model weights.

## Rules

1. **No automatic downloads.** Weights are never fetched at API or worker startup.
2. **Every model is declared** in `manifests/<name>.json` with source, version,
   license, checksum and expected directory.
3. **Code licenses do not cover weights.** Check each model card before use.
4. Weights are stored under `models/weights/<name>/` (git-ignored) or in a
   read-only volume in Docker.

## Currently verified

| Model | Task | Distribution | License |
| --- | --- | --- | --- |
| rapidocr-ppocrv4 (PP-OCRv4 ONNX) | OCR | Bundled in `rapidocr-onnxruntime==1.4.4` | Apache-2.0 |

MONAI / PyTorch medical imaging models and ECG models are **not** included in
this release. The `torch-worker` image is defined but no weights are shipped.
The implemented `torchscript_2d` adapter refuses to run without an explicitly
configured, existing weight path.
