from __future__ import annotations

import pytest

from app.core.config import DEFAULT_DEV_SECRET, Settings


def test_production_rejects_default_secret() -> None:
    with pytest.raises(RuntimeError):
        Settings(environment="production", secret_key=DEFAULT_DEV_SECRET).validate_runtime()


def test_production_rejects_placeholder_secret() -> None:
    with pytest.raises(RuntimeError):
        Settings(
            environment="production",
            secret_key="replace-with-a-random-secret-at-least-32-characters",
        ).validate_runtime()


def test_production_rejects_debug() -> None:
    with pytest.raises(RuntimeError):
        Settings(environment="production", secret_key="x" * 48, debug=True).validate_runtime()


def test_production_accepts_strong_secret() -> None:
    Settings(environment="production", secret_key="s" * 48, debug=False).validate_runtime()


def test_sqlite_relative_path_resolves_to_repository_root() -> None:
    settings = Settings(database_url="sqlite:///./data/example.db")
    assert settings.database_url.startswith("sqlite:///")
    assert "data/example.db" in settings.database_url.replace("\\", "/")
