# MinIO

Object storage for original documents, rendered page images and future DICOM /
model outputs.

- Enabled in Compose via `MEDATLAS_STORAGE_BACKEND=minio`.
- The API creates the `medatlas` bucket if it does not exist.
- Local development uses the filesystem backend instead.
- **License note:** MinIO server is AGPL-3.0. Review obligations before
  distribution; see `THIRD_PARTY_DEPENDENCIES.md`.
- Production: restrict the console port, use TLS, dedicated credentials, and add
  lifecycle/retention policies for PHI.

The MinIO client implementation (`backend/app/storage/__init__.py`) is not yet
integration-tested against a running server.
