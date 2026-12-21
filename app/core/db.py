"""Database engine and session dependency (Rule 01).

The engine is created from :class:`app.core.config.Settings` so no module needs
to know the connection string. ``check_same_thread`` is only disabled for
SQLite, and SQL echoing is driven by configuration instead of hardcoded.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from sqlalchemy.engine import Engine
from sqlmodel import Session, create_engine

from app.core.config import Settings, get_settings

_engine: Engine | None = None


def _build_engine(settings: Settings) -> Engine:
    connect_args: dict[str, object] = {}
    if settings.database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        # Ensure the parent directory exists for file-backed SQLite databases.
        url_path = settings.database_url.removeprefix("sqlite:///")
        if url_path and url_path != ":memory:":
            Path(url_path).parent.mkdir(parents=True, exist_ok=True)
    return create_engine(
        settings.database_url,
        echo=settings.database_echo,
        connect_args=connect_args,
    )


def get_engine(settings: Settings | None = None) -> Engine:
    """Return the process-wide engine, creating it on first use."""
    global _engine
    if _engine is None:
        _engine = _build_engine(settings or get_settings())
    return _engine


def set_engine(engine: Engine | None) -> None:
    """Replace or reset the engine (used by tests to isolate databases)."""
    global _engine
    _engine = engine


def get_session() -> Iterator[Session]:
    """FastAPI dependency yielding a session that is always closed."""
    with Session(get_engine()) as session:
        yield session
