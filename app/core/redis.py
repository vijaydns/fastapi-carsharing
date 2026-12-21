"""Shared async Redis client and cache helper (Rule 01, Rule 03).

Uses ``redis.asyncio``. Cache failures degrade to a miss rather than surfacing
as request errors, so a Redis outage never takes the API down.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Final

from redis.asyncio import Redis

from app.core.config import Settings
from app.core.logging import bind, get_logger

logger = get_logger("carsharing.cache")

CACHE_KEY_PREFIX: Final[str] = "carsharing:cars"


class Cache:
    """Small typed wrapper that never raises on an unreachable Redis."""

    def __init__(self, client: Redis | None) -> None:
        self._client = client

    @property
    def available(self) -> bool:
        return self._client is not None

    async def get_json(self, key: str) -> Any | None:
        if self._client is None:
            bind(cache_hit=False)
            return None
        try:
            raw = await self._client.get(key)
        except Exception:
            logger.warning("cache_get_failed", cache_key=key, exc_info=True)
            bind(cache_hit=False)
            return None
        if raw is None:
            bind(cache_hit=False)
            return None
        bind(cache_hit=True)
        return json.loads(raw)

    async def set_json(self, key: str, value: Any, ttl_seconds: int) -> None:
        if self._client is None or ttl_seconds <= 0:
            return
        try:
            await self._client.set(key, json.dumps(value), ex=ttl_seconds)
        except Exception:
            logger.warning("cache_set_failed", cache_key=key, exc_info=True)

    async def invalidate(self, *keys: str) -> None:
        if self._client is None or not keys:
            return
        try:
            await self._client.delete(*keys)
        except Exception:
            logger.warning("cache_invalidate_failed", keys=list(keys), exc_info=True)

    async def invalidate_prefix(self, pattern: str) -> int:
        """Delete every key matching ``pattern``; return the number removed."""
        if self._client is None:
            return 0
        try:
            keys = [key async for key in self._client.scan_iter(match=pattern, count=100)]
            if not keys:
                return 0
            removed = await self._client.delete(*keys)
        except Exception:
            logger.warning("cache_invalidate_failed", pattern=pattern, exc_info=True)
            return 0
        return int(removed)


async def create_client(settings: Settings) -> Redis | None:
    """Create and ping a client; return ``None`` if Redis is unreachable."""
    client: Redis = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        await client.ping()
    except Exception:
        logger.warning("redis_unavailable", redis_url=settings.redis_url)
        await client.aclose()
        return None
    logger.info("redis_connected")
    return client


@asynccontextmanager
async def lifespan_client(settings: Settings) -> AsyncIterator[Cache]:
    """Manage the Redis connection for the application lifespan."""
    client = await create_client(settings)
    try:
        yield Cache(client)
    finally:
        if client is not None:
            await client.aclose()
