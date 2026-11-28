# PyTorch imaging worker

The optional `torch-worker` runs TorchScript segmentation tasks from the Celery
`imaging` queue. It contains no model weights.

- Build/start explicitly with `docker compose --profile torch up -d torch-worker`.
- Operator-supplied weights are mounted read-only from `./models` to `/app/models`.
- A model must be registered with `metadata.adapter = "torchscript_2d"` and a
  `weight_path` that exists inside the worker container.
- Weights are never downloaded automatically.
- The repository ships **no clinical model** and the synthetic model used in
  tests is not a diagnostic device.

Model-specific 3D/label-map adapters are still future work. See
`modules/medical_imaging/inference.py` and
`docs/modules/medical-imaging.md`.
