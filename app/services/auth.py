"""Authentication service: lookup, password verification, token issuance."""

from __future__ import annotations

from sqlmodel import Session, select

from app.core.config import Settings
from app.core.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    verify_password,
)
from app.errors import InvalidCredentialsError
from app.models import User


def authenticate(session: Session, username: str, password: str, settings: Settings) -> str:
    """Return a signed access token, or raise :class:`InvalidCredentialsError`."""
    user = session.exec(select(User).where(User.username == username)).first()
    if user is None or not verify_password(password, user.password_hash):
        raise InvalidCredentialsError("Incorrect username or password")
    return create_access_token(user.username, settings)


def user_from_token(session: Session, token: str, settings: Settings) -> User:
    """Resolve the user identified by a JWT, or raise :class:`InvalidCredentialsError`."""
    try:
        username = decode_access_token(token, settings)
    except TokenError as exc:
        raise InvalidCredentialsError("Could not validate credentials") from exc

    user = session.exec(select(User).where(User.username == username)).first()
    if user is None:
        raise InvalidCredentialsError("Could not validate credentials")
    return user
