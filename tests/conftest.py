"""Offline test harness (Rule 01: fakeredis, no live Redis, no committed DB).

Every fixture is self-contained: SQLite lives in memory, Redis is fakeredis, and
settings are injected rather than read from the developer's environment.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import fakeredis.aioredis
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core import db as db_module
from app.core.config import Settings, get_settings
from app.core.redis import Cache
from app.core.security import hash_password
from app.dependencies import get_cache
from app.main import create_app
from app.models import User

TEST_USERNAME = "reindert"
TEST_PASSWORD = "correct-horse-battery-staple"


@pytest.fixture
def settings() -> Settings:
    """Settings isolated from the environment and any .env file."""
    return Settings(
        _env_file=None,
        environment="test",
        database_url="sqlite://",
        cache_ttl_seconds=30,
        jwt_secret="test-secret-value-that-is-long-enough",
        log_level="WARNING",
    )


@pytest.fixture
def engine() -> Iterator[Any]:
    """In-memory SQLite engine shared across connections within a test."""
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    db_module.set_engine(test_engine)
    SQLModel.metadata.create_all(test_engine)
    yield test_engine
    db_module.set_engine(None)


@pytest.fixture
def session(engine: Any) -> Iterator[Session]:
    with Session(engine) as active_session:
        yield active_session


@pytest.fixture
def user(session: Session) -> User:
    """A persisted user with a known password."""
    created = User(username=TEST_USERNAME, password_hash=hash_password(TEST_PASSWORD))
    session.add(created)
    session.commit()
    session.refresh(created)
    return created


@pytest.fixture
def cache() -> Cache:
    """Cache backed by fakeredis; never touches a live server."""
    return Cache(fakeredis.aioredis.FakeRedis(decode_responses=True))


@pytest.fixture
def app(settings: Settings, engine: Any, cache: Cache):
    """Application with settings, engine, and fakeredis cache injected."""
    application = create_app(settings)
    # Set before startup so the lifespan keeps our cache instead of dialling Redis.
    application.state.cache = cache
    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_cache] = lambda: cache
    return application


@pytest.fixture
def client(app, user: User) -> Iterator[TestClient]:
    """TestClient with lifespan running; a test user always exists."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers(client: TestClient) -> dict[str, str]:
    """Authorization header holding a real, signed JWT."""
    response = client.post(
        "/auth/token",
        data={"username": TEST_USERNAME, "password": TEST_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture(autouse=True)
def _clear_settings_cache() -> Iterator[None]:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
