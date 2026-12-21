"""Request/response schemas (Rule 01).

Pure Pydantic v2 models. ORM table models live in :mod:`app.models` and are
never returned directly from a route.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class UserOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - OAuth2 token type, not a secret


class TripInput(BaseModel):
    start: int
    end: int
    description: str


class TripOutput(TripInput):
    model_config = ConfigDict(from_attributes=True)

    id: int
    car_id: int


class CarInput(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "size": "m",
                    "doors": 5,
                    "transmission": "manual",
                    "fuel": "hybrid",
                }
            ]
        }
    )

    size: str
    fuel: str | None = "electric"
    doors: int
    transmission: str | None = "auto"


class CarOutput(CarInput):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trips: list[TripOutput] = Field(default_factory=list)
