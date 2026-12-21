"""Async Redis cache behavior against fakeredis (Rule 01)."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.redis import Cache
from app.models import Car


def _add_car(session: Session, size: str = "m", doors: int = 5) -> Car:
    car = Car(size=size, doors=doors, fuel="electric", transmission="auto")
    session.add(car)
    session.commit()
    session.refresh(car)
    return car


async def test_cache_round_trip(cache: Cache) -> None:
    await cache.set_json("k", {"a": 1}, ttl_seconds=60)
    assert await cache.get_json("k") == {"a": 1}


async def test_cache_miss_returns_none(cache: Cache) -> None:
    assert await cache.get_json("absent") is None


async def test_cache_without_client_degrades_to_miss() -> None:
    offline = Cache(None)
    assert await offline.get_json("k") is None
    # Writes and invalidations must not raise when Redis is unavailable.
    await offline.set_json("k", {"a": 1}, ttl_seconds=60)
    await offline.invalidate("k")


async def test_cache_invalidate(cache: Cache) -> None:
    await cache.set_json("k", {"a": 1}, ttl_seconds=60)
    await cache.invalidate("k")
    assert await cache.get_json("k") is None


async def test_second_list_request_is_served_from_cache(
    client: TestClient, session: Session, cache: Cache
) -> None:
    _add_car(session, size="xl", doors=6)

    first = client.get("/api/cars/")
    assert first.status_code == 200
    assert len(first.json()) == 1

    # Mutate the database directly: a cache hit must hide this change.
    _add_car(session, size="s", doors=2)
    second = client.get("/api/cars/")
    assert len(second.json()) == 1, "expected the cached page to be reused"

    # A write through the API invalidates the cache.
    client.post(
        "/api/cars/",
        json={"doors": 3, "size": "m"},
        headers=auth_headers_for(client),
    )
    third = client.get("/api/cars/")
    assert len(third.json()) == 3


def auth_headers_for(client: TestClient) -> dict[str, str]:
    from tests.conftest import TEST_PASSWORD, TEST_USERNAME

    response = client.post(
        "/auth/token",
        data={"username": TEST_USERNAME, "password": TEST_PASSWORD},
    )
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
