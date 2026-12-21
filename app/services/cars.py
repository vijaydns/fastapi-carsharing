"""Car and trip business logic (Rule 01).

Routers call into this module; it never imports ``fastapi`` and never touches
the Redis client directly beyond the injected cache helper.
"""

from __future__ import annotations

from sqlmodel import Session, select

from app.core.redis import CACHE_KEY_PREFIX, Cache
from app.errors import BadTripError, CarNotFoundError
from app.models import Car, Trip
from app.schemas import CarInput, CarOutput, TripInput


def _list_key(size: str | None, doors: int | None) -> str:
    """Build a deterministic cache key for the car list filters."""
    return f"{CACHE_KEY_PREFIX}:list:size={size or '*'}:doors={doors or '*'}"


def list_cars(
    session: Session,
    *,
    size: str | None = None,
    doors: int | None = None,
) -> list[Car]:
    """Return cars, optionally filtered by size and minimum door count."""
    query = select(Car)
    if size:
        query = query.where(Car.size == size)
    if doors:
        query = query.where(Car.doors >= doors)
    return list(session.exec(query).all())


def get_car(session: Session, car_id: int) -> Car:
    """Return a car or raise :class:`CarNotFoundError`."""
    car = session.get(Car, car_id)
    if car is None:
        raise CarNotFoundError(car_id)
    return car


def create_car(session: Session, car_input: CarInput) -> Car:
    """Persist a new car."""
    car = Car.model_validate(car_input)
    session.add(car)
    session.commit()
    session.refresh(car)
    return car


def update_car(session: Session, car_id: int, new_data: CarInput) -> Car:
    """Replace the mutable attributes of an existing car."""
    car = get_car(session, car_id)
    car.size = new_data.size
    car.fuel = new_data.fuel
    car.doors = new_data.doors
    car.transmission = new_data.transmission
    session.add(car)
    session.commit()
    session.refresh(car)
    return car


def delete_car(session: Session, car_id: int) -> None:
    """Delete a car by id or raise :class:`CarNotFoundError`."""
    car = get_car(session, car_id)
    session.delete(car)
    session.commit()


def create_trip(session: Session, car_id: int, trip_input: TripInput) -> Trip:
    """Append a trip to a car, rejecting trips that end before they start."""
    if trip_input.end < trip_input.start:
        raise BadTripError("Trip end before start")
    car = get_car(session, car_id)
    trip = Trip.model_validate(trip_input, update={"car_id": car_id})
    car.trips.append(trip)
    session.add(car)
    session.commit()
    session.refresh(trip)
    return trip


async def list_cars_cached(
    session: Session,
    cache: Cache,
    *,
    size: str | None = None,
    doors: int | None = None,
    ttl_seconds: int = 0,
) -> list[dict[str, object]]:
    """Return car rows as serialisable dicts, using the cache when possible."""
    key = _list_key(size, doors)
    cached = await cache.get_json(key)
    if cached is not None:
        return cached

    payload = [
        CarOutput.model_validate(car).model_dump(mode="json")
        for car in list_cars(session, size=size, doors=doors)
    ]
    await cache.set_json(key, payload, ttl_seconds)
    return payload


async def invalidate_car_cache(cache: Cache) -> None:
    """Drop every cached car-list page after a mutation.

    Keys are filter-specific (``...:list:size=*:doors=*``), so invalidation must
    match the whole family rather than a single key.
    """
    await cache.invalidate_prefix(f"{CACHE_KEY_PREFIX}:list:*")
