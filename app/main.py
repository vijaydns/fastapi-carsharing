"""Application factory and lifespan (Rule 01, Rule 04)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from sqlmodel import SQLModel

from app.core import db
from app.core.config import Settings, get_settings
from app.core.logging import ObservabilityMiddleware, configure_logging, get_logger
from app.core.redis import Cache, lifespan_client
from app.errors import (
    BadTripError,
    CarNotFoundError,
    bad_trip_handler,
    car_not_found_handler,
)
from app.routers import auth, cars, web

logger = get_logger("carsharing.main")

COOKIE_NAME = "cars_cookie"
COOKIE_VALUE = "you_visited_the_carsharing_app"


def _create_schema(settings: Settings) -> None:
    """Create tables for local/test only; production uses real migrations."""
    engine = db.get_engine(settings)
    SQLModel.metadata.create_all(engine)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Wire logging, schema, and the Redis client to the app lifetime."""
    settings: Settings = getattr(app.state, "settings", None) or get_settings()
    configure_logging(settings)
    logger.info("app_starting", environment=settings.environment)

    if settings.is_local:
        _create_schema(settings)

    injected: Cache | None = getattr(app.state, "cache", None)
    if injected is not None:
        # Tests (and future embedders) may supply their own cache, e.g. fakeredis.
        yield
        logger.info("app_stopped")
        return

    async with lifespan_client(settings) as cache:
        app.state.cache = cache
        try:
            yield
        finally:
            app.state.cache = None
    logger.info("app_stopped")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = settings or get_settings()
    app = FastAPI(title="Car Sharing", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings

    # Order matters: observability is outermost so every request is correlated.
    app.add_middleware(ObservabilityMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.add_exception_handler(CarNotFoundError, car_not_found_handler)
    app.add_exception_handler(BadTripError, bad_trip_handler)

    app.include_router(cars.router)
    app.include_router(auth.router)
    app.include_router(web.router)

    @app.middleware("http")
    async def add_cars_cookie(request: Request, call_next):  # type: ignore[no-untyped-def]
        response: Response = await call_next(request)
        response.set_cookie(
            key=COOKIE_NAME,
            value=COOKIE_VALUE,
            httponly=True,
            samesite="lax",
        )
        return response

    return app


app = create_app()


def main() -> None:
    """Run the development server."""
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)


if __name__ == "__main__":
    main()
