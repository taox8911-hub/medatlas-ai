# ADR-0006: Honest GPU capability reporting

- **Status:** Accepted
- **Date:** 2026-11-27

## Context

A host may have an NVIDIA GPU while the inference runtime still uses CPU. Users
must not see "GPU accelerated" when `onnxruntime-gpu` or CUDA libraries are
missing.

## Decision

- Detect separately:
  - `nvidia-smi` GPUs, driver version and driver-reported CUDA version;
  - onnxruntime version and available execution providers;
  - PyTorch installation and `torch.cuda.is_available()`;
  - OCR engine's actual device.
- Report `ocr_engine_device` as the engine's real device.
- Report the imaging runtime's PyTorch/CUDA status from the process that runs
  inference (the Celery `imaging` worker), never from the CPU-only API image.
- OCR engine health check attempts to load; failures are reported.
- Requesting CUDA without `CUDAExecutionProvider` raises an explicit error.
- CUDA Toolkit on the host is documented as different from the container runtime.

## Consequences

- The Dashboard can show "GPU detected, OCR on CPU", which is expected and not a
  failure.
- GPU OCR requires the dedicated GPU worker image (`onnxruntime-gpu`).
- No fallback that reports success without running inference.
