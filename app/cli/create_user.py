"""Create a user in the configured database.

Replaces the legacy root-level ``create_user.py``, which duplicated the engine
configuration.

Usage::

    uv run python -m app.cli.create_user <username> <password>
    uv run python -m app.cli.create_user        # interactive prompt
"""

from __future__ import annotations

import sys
from getpass import getpass

from sqlmodel import Session, SQLModel, select

from app.core.config import get_settings
from app.core.db import get_engine
from app.core.security import hash_password
from app.models import User


def create_user(username: str, password: str) -> User:
    """Insert a user, raising ``ValueError`` if the username is taken."""
    engine = get_engine()
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        existing = session.exec(select(User).where(User.username == username)).first()
        if existing is not None:
            raise ValueError(f"User {username!r} already exists.")
        user = User(username=username, password_hash=hash_password(password))
        session.add(user)
        session.commit()
        session.refresh(user)
        return user


def main(argv: list[str] | None = None) -> None:
    settings = get_settings()
    print(f"Target database: {settings.database_url}")

    args = sys.argv[1:] if argv is None else argv
    if len(args) >= 2:
        username, password = args[0].strip(), args[1]
    else:
        username = input("Please enter username\n").strip()
        password = getpass("Please enter password\n")

    if not username or not password:
        raise SystemExit("Username and password are required.")
    user = create_user(username, password)
    print(f"Created user {user.username!r} (id={user.id}).")


if __name__ == "__main__":
    main()
