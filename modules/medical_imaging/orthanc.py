"""Minimal, typed Orthanc REST client.

Orthanc is optional.  All methods raise ``OrthancUnavailableError`` when the
service cannot be reached so that callers do not mistake an outage for an
empty study list.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


class OrthancError(RuntimeError):
    pass


class OrthancUnavailableError(OrthancError):
    pass


@dataclass
class OrthancConfig:
    base_url: str = "http://localhost:8042"
    username: str | None = None
    password: str | None = None
    timeout_s: float = 10.0


class OrthancClient:
    def __init__(self, config: OrthancConfig | None = None, transport: Any | None = None) -> None:
        self.config = config or OrthancConfig()
        auth = None
        if self.config.username:
            auth = (self.config.username, self.config.password or "")
        self._client = httpx.Client(
            base_url=self.config.base_url.rstrip("/"),
            auth=auth,
            timeout=self.config.timeout_s,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> OrthancClient:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            response = self._client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise OrthancUnavailableError(
                f"Orthanc is unreachable at {self.config.base_url}: {exc}"
            ) from exc
        if response.status_code >= 400:
            raise OrthancError(
                f"Orthanc returned HTTP {response.status_code} for {path}: {response.text[:300]}"
            )
        return response

    def health(self) -> dict[str, Any]:
        response = self._request("GET", "/system")
        return {
            "available": True,
            "url": self.config.base_url,
            "system": response.json(),
        }

    def upload_instance(self, dicom_bytes: bytes) -> dict[str, Any]:
        response = self._request(
            "POST", "/instances", content=dicom_bytes, headers={"Content-Type": "application/dicom"}
        )
        return response.json()

    def list_studies(self) -> list[str]:
        return list(self._request("GET", "/studies").json())

    def study(self, study_id: str) -> dict[str, Any]:
        return dict(self._request("GET", f"/studies/{study_id}").json())

    def list_series(self, study_id: str) -> list[str]:
        return list(self._request("GET", f"/studies/{study_id}/series").json())

    def series(self, series_id: str) -> dict[str, Any]:
        return dict(self._request("GET", f"/series/{series_id}").json())

    def list_instances(self, series_id: str) -> list[str]:
        return list(self._request("GET", f"/series/{series_id}/instances").json())

    def instance_file(self, instance_id: str) -> bytes:
        return self._request("GET", f"/instances/{instance_id}/file").content
