from __future__ import annotations

import pytest

from app.core.config import Settings


def test_gpu_defaults_are_safe_for_small_cards() -> None:
    settings = Settings()
    assert settings.gpu_batch_size == 1
    assert settings.gpu_empty_cache is True


def test_gpu_batch_size_must_be_positive() -> None:
    with pytest.raises(ValueError, match="MEDATLAS_GPU_BATCH_SIZE"):
        Settings(gpu_batch_size=0)
