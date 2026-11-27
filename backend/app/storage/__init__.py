from __future__ import annotations

from pathlib import Path
from typing import Protocol

from app.core.config import settings


class StorageError(RuntimeError):
    pass


class StorageBackend(Protocol):
    name: str

    def put_bytes(self, key: str, data: bytes, content_type: str | None = None) -> None: ...

    def get_bytes(self, key: str) -> bytes: ...

    def delete(self, key: str) -> None: ...

    def exists(self, key: str) -> bool: ...


def _validate_key(key: str) -> str:
    normalized = key.replace("\\", "/").lstrip("/")
    if not normalized or ".." in normalized.split("/") or ":" in normalized:
        raise StorageError("Invalid storage key.")
    return normalized


class LocalStorage:
    """Filesystem backend used for local development and single-node setups."""

    name = "local"

    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root or settings.storage_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        safe = _validate_key(key)
        path = (self.root / safe).resolve()
        if self.root not in path.parents and path != self.root:
            raise StorageError("Path traversal detected.")
        return path

    def put_bytes(self, key: str, data: bytes, content_type: str | None = None) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)

    def get_bytes(self, key: str) -> bytes:
        path = self._path(key)
        if not path.is_file():
            raise StorageError(f"Object not found: {key}")
        return path.read_bytes()

    def delete(self, key: str) -> None:
        path = self._path(key)
        if path.is_file():
            path.unlink()

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()


class MinioStorage:
    """S3-compatible object storage. Imported lazily to keep local dev light."""

    name = "minio"

    def __init__(self, client=None, bucket: str | None = None) -> None:
        try:
            from minio import Minio
        except ImportError as exc:  # pragma: no cover - dependency guard
            raise StorageError(
                "MinIO backend selected but the 'minio' package is not installed."
            ) from exc
        self.client = client or Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
        self.bucket = bucket or settings.minio_bucket
        if not self.client.bucket_exists(self.bucket):
            self.client.make_bucket(self.bucket)

    def put_bytes(self, key: str, data: bytes, content_type: str | None = None) -> None:
        import io

        safe = _validate_key(key)
        self.client.put_object(
            self.bucket,
            safe,
            io.BytesIO(data),
            length=len(data),
            content_type=content_type or "application/octet-stream",
        )

    def get_bytes(self, key: str) -> bytes:
        response = None
        try:
            response = self.client.get_object(self.bucket, _validate_key(key))
            return response.read()
        except Exception as exc:  # minio raises S3Error
            raise StorageError(f"Object not found or unreadable: {key}") from exc
        finally:
            if response is not None:
                response.close()
                response.release_conn()

    def delete(self, key: str) -> None:
        self.client.remove_object(self.bucket, _validate_key(key))

    def exists(self, key: str) -> bool:
        try:
            self.client.stat_object(self.bucket, _validate_key(key))
            return True
        except Exception:
            return False


def build_storage() -> StorageBackend:
    if settings.storage_backend == "minio":
        return MinioStorage()
    return LocalStorage()


_storage: StorageBackend | None = None


def get_storage() -> StorageBackend:
    global _storage
    if _storage is None:
        _storage = build_storage()
    return _storage


def probe_storage() -> dict[str, object]:
    """Write/delete a probe object to verify the configured backend really works."""
    import uuid

    try:
        storage = get_storage()
        key = f"health/probe-{uuid.uuid4().hex}"
        storage.put_bytes(key, b"ok", "text/plain")
        storage.delete(key)
        return {"ok": True, "backend": storage.name}
    except Exception as exc:
        return {
            "ok": False,
            "backend": settings.storage_backend,
            "error": str(exc),
        }
