"""Text normalisation shared by OCR, table and field extraction."""

from __future__ import annotations

import re
import unicodedata

_WHITESPACE_RE = re.compile(r"[ \t\u00a0\u3000]+")
_MULTI_NEWLINE_RE = re.compile(r"\n{3,}")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def normalize_text(text: str, *, lowercase: bool = False) -> str:
    """Normalise OCR text without destroying medically meaningful symbols.

    Full-width characters are folded to their NFKC form, unified whitespace is
    collapsed, and control characters are removed.  The original text is always
    kept next to the normalised text by callers.
    """
    cleaned = unicodedata.normalize("NFKC", text or "")
    cleaned = _CONTROL_RE.sub("", cleaned)
    cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
    lines = [_WHITESPACE_RE.sub(" ", line).strip() for line in cleaned.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = _MULTI_NEWLINE_RE.sub("\n\n", cleaned).strip()
    return cleaned.lower() if lowercase else cleaned


def compact_text(text: str) -> str:
    """Join lines into one whitespace-free string for label matching."""
    return re.sub(r"\s+", "", normalize_text(text))


def safe_text(value: str | None, limit: int = 4000) -> str | None:
    if value is None:
        return None
    value = normalize_text(value)
    return value[:limit]
