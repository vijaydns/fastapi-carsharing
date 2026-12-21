"""Authentication endpoints (Rule 01). Tokens are signed JWTs."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.dependencies import SessionDep, SettingsDep, get_current_user
from app.errors import InvalidCredentialsError
from app.schemas import TokenResponse, UserOutput
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/token", response_model=TokenResponse)
def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: SessionDep,
    settings: SettingsDep,
) -> TokenResponse:
    try:
        token = auth_service.authenticate(
            session,
            username=form_data.username,
            password=form_data.password,
            settings=settings,
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserOutput)
def read_current_user(user: Annotated[UserOutput, Depends(get_current_user)]) -> UserOutput:
    return user
