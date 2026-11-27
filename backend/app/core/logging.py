"""Logging configuration with basic PHI redaction helpers."""

from __future__ import annotations

import logging
import re
import sys

from app.core.config import settings

_PATIENT_NAME_RE = re.compile(r"(patient[_ ]?name\s*[=:]\s*)([^\s,;]+)", re.IGNORECASE)
_MRN_RE = re.compile(r"\b(MRN\s*[:=]\s*)([A-Za-z0-9-]+)", re.IGNORECASE)


def redact(text: str) -> str:
    """Redact obvious identifiers before writing to logs."""
    text = _PATIENT_NAME_RE.sub(r"\1[REDACTED]", text)
    text = _MRN_RE.sub(r"\1[REDACTED]", text)
    return text


class _RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:  # noqa: A003
        try:
            record.msg = redact(str(record.msg))
        except Exception:  # pragma: no cover - defensive
            pass
        return True


def configure_logging() -> None:
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    handler.addFilter(_RedactingFilter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    logging.getLogger("uvicorn.access").addFilter(_RedactingFilter())


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
