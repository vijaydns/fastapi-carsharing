"""Shared FastAPI dependencies (Rule 01)."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlmodel import Session

from app.core.config import Settings, get_settings
from app.core.db import get_session
from app.core.redis import Cache
from app.errors import unauthorized
from app.models import User
from app.schemas import UserOutput
from app.services import auth as auth_service

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_cache(request: Request) -> Cache:
    """Return the cache handle created during application startup."""
    return request.app.state.cache


CacheDep = Annotated[Cache, Depends(get_cache)]


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    session: SessionDep,
    settings: SettingsDep,
) -> UserOutput:
    """Resolve and validate the caller from a signed JWT."""
    from app.errors import InvalidCredentialsError

    try:
        user: User = auth_service.user_from_token(session, token, settings)
    except InvalidCredentialsError as exc:
        raise unauthorized(str(exc)) from exc
    return UserOutput.model_validate(user)
