"""Domain errors and their HTTP mappings (Rule 01).

Services raise these; routers translate them into HTTP responses. No service
module imports ``fastapi``.
"""

from __future__ import annotations

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse


class DomainError(Exception):
    """Base class for business-rule violations."""


class CarNotFoundError(DomainError):
    def __init__(self, car_id: int) -> None:
        self.car_id = car_id
        super().__init__(f"No car with id={car_id}.")


class BadTripError(DomainError):
    """Raised when a trip ends before it starts."""


class InvalidCredentialsError(DomainError):
    """Raised when a username/password pair or token is rejected."""


async def car_not_found_handler(_: Request, exc: CarNotFoundError) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": str(exc)},
    )


async def bad_trip_handler(_: Request, exc: BadTripError) -> JSONResponse:
    # Preserves the legacy response body exactly.
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"message": "Bad Trip"},
    )


def unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )
