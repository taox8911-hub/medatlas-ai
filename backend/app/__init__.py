"""MedAtlas AI backend application package.

The repository keeps reusable AI modules in the top-level ``modules`` package
so that they can also be used by standalone workers.  Ensure the repository
root is importable when the backend is started from ``backend/``.
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

__version__ = "0.1.0"
