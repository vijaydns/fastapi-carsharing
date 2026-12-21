"""Password hashing and JWT issuance/verification (Rule 01, Rule 03).

``passlib`` is deliberately not used: it is unmaintained and fails against
modern ``bcrypt``. ``pwdlib`` with Argon2 is the maintained equivalent.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import Settings

_password_hash = PasswordHash.recommended()

_CREDENTIALS_EXCEPTION_MESSAGE = "Could not validate credentials"


class TokenError(Exception):
    """Raised when a token is missing, malformed, expired, or unverifiable."""


def hash_password(password: str) -> str:
    """Hash a plaintext password with Argon2."""
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored hash."""
    try:
        return _password_hash.verify(password, password_hash)
    except Exception:
        return False


def create_access_token(subject: str, settings: Settings) -> str:
    """Issue a signed JWT whose ``sub`` claim is the subject."""
    issued_at = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": subject,
        "iat": issued_at,
        "exp": issued_at + timedelta(seconds=settings.jwt_ttl_seconds),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str, settings: Settings) -> str:
    """Return the ``sub`` claim of a valid token or raise :class:`TokenError`."""
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except jwt.PyJWTError as exc:
        raise TokenError(_CREDENTIALS_EXCEPTION_MESSAGE) from exc

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise TokenError(_CREDENTIALS_EXCEPTION_MESSAGE)
    return subject
