"""Observability wiring (Rule 04).

This module is a thin adapter over the mandated ``org_observability`` package.
Nothing here re-implements logging primitives: structured JSON output, the
non-blocking ``QueueHandler``/``QueueListener`` plumbing, and PII scrubbing all
come from the shared package.
"""

from __future__ import annotations

from typing import Any, Final

from org_observability import (
    ObservabilityMiddleware,
    bind_log_fields,
    clear_log_fields,
)
from org_observability import configure_logging as _configure_logging
from org_observability import get_logger as _get_logger

from app.core.config import Settings

DEFAULT_LOGGER_NAME: Final[str] = "carsharing"

__all__ = [
    "DEFAULT_LOGGER_NAME",
    "ObservabilityMiddleware",
    "bind",
    "configure_logging",
    "get_logger",
    "reset_bindings",
]


def configure_logging(settings: Settings) -> None:
    """Configure structured logging once per process."""
    _configure_logging(
        service_name=settings.service_name,
        env=settings.environment,
        level=settings.log_level,
        backend=settings.log_backend,
    )


def get_logger(name: str = DEFAULT_LOGGER_NAME) -> Any:
    """Return a bound structured logger."""
    return _get_logger(name)


def bind(**fields: Any) -> None:
    """Bind dynamic, searchable fields (e.g. ``user_id``, ``cache_hit``)."""
    bind_log_fields(**fields)


def reset_bindings() -> None:
    """Clear request-scoped fields so nothing leaks across requests."""
    clear_log_fields()
