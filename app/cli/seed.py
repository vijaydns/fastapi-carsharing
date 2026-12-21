"""Seed cars from ``cars.json`` into the configured database.

The legacy repository committed ``cars.json`` with no loader; this makes the
seed data reproducible via ``python -m app.cli.seed``.
"""

from __future__ import annotations

import json
from pathlib import Path

from sqlmodel import Session, SQLModel

from app.core.db import get_engine
from app.models import Car

SEED_FILE = Path(__file__).resolve().parent.parent.parent / "cars.json"


def load_seed_rows(path: Path = SEED_FILE) -> list[dict[str, object]]:
    if not path.exists():
        raise FileNotFoundError(f"Seed file not found: {path}")
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list):
        raise ValueError("Seed file must contain a JSON list of cars.")
    return rows


def seed(path: Path = SEED_FILE) -> int:
    """Insert seed cars and return the number inserted."""
    rows = load_seed_rows(path)
    engine = get_engine()
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        for row in rows:
            session.add(Car.model_validate(row))
        session.commit()
    return len(rows)


def main() -> None:
    count = seed()
    print(f"Seeded {count} cars.")


if __name__ == "__main__":
    main()
