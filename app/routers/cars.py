"""Car and trip endpoints. Thin HTTP layer over :mod:`app.services.cars`."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.dependencies import CacheDep, SessionDep, SettingsDep, get_current_user
from app.schemas import CarInput, CarOutput, TripInput, TripOutput, UserOutput
from app.services import cars as cars_service

router = APIRouter(prefix="/api/cars", tags=["cars"])

CurrentUser = Annotated[UserOutput, Depends(get_current_user)]


@router.get("/", response_model=list[CarOutput])
async def get_cars(
    session: SessionDep,
    cache: CacheDep,
    settings: SettingsDep,
    size: str | None = None,
    doors: int | None = None,
) -> list[dict[str, object]]:
    return await cars_service.list_cars_cached(
        session,
        cache,
        size=size,
        doors=doors,
        ttl_seconds=settings.cache_ttl_seconds,
    )


@router.get("/{car_id}", response_model=CarOutput)
def car_by_id(session: SessionDep, car_id: int) -> CarOutput:
    car = cars_service.get_car(session, car_id)
    return CarOutput.model_validate(car)


@router.post("/", response_model=CarOutput)
async def add_car(
    session: SessionDep,
    cache: CacheDep,
    _user: CurrentUser,
    car_input: CarInput,
) -> CarOutput:
    car = cars_service.create_car(session, car_input)
    await cars_service.invalidate_car_cache(cache)
    return CarOutput.model_validate(car)


@router.put("/{car_id}", response_model=CarOutput)
async def change_car(
    session: SessionDep,
    cache: CacheDep,
    _user: CurrentUser,
    car_id: int,
    new_data: CarInput,
) -> CarOutput:
    car = cars_service.update_car(session, car_id, new_data)
    await cars_service.invalidate_car_cache(cache)
    return CarOutput.model_validate(car)


@router.delete(
    "/{car_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def remove_car(
    session: SessionDep,
    cache: CacheDep,
    _user: CurrentUser,
    car_id: int,
) -> Response:
    cars_service.delete_car(session, car_id)
    await cars_service.invalidate_car_cache(cache)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{car_id}/trips", response_model=TripOutput)
async def add_trip(
    session: SessionDep,
    cache: CacheDep,
    car_id: int,
    trip_input: TripInput,
) -> TripOutput:
    trip = cars_service.create_trip(session, car_id, trip_input)
    await cars_service.invalidate_car_cache(cache)
    return TripOutput.model_validate(trip)
