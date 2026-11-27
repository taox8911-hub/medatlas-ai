# PyTorch / MONAI worker (not implemented)

This directory is reserved for the isolated PyTorch + MONAI inference worker.
The container definition exists at
`infrastructure/docker/Dockerfile.torch-worker` (profile `torch`), but:

- no medical imaging model weights are bundled or downloaded automatically;
- no model-specific inference adapter is implemented;
- the generic adapter raises an explicit error when prerequisites are missing.

Do not describe imaging segmentation as working until a real model adapter and
weights are registered and tested. See `modules/medical_imaging/monai_adapter.py`.
