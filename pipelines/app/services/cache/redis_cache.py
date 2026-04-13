from __future__ import annotations

import json
from typing import Any
import redis.asyncio as redis

from app.config import settings


class RedisCache:
    def __init__(self) -> None:
        self.r = redis.from_url(settings.DB_SETTINGS.REDIS_URL, decode_responses=True)

    async def get_json(self, key: str) -> Any | None:
        val = await self.r.get(key)
        return None if val is None else json.loads(val)

    async def set_json(self, key: str, value: Any, ttl_seconds: int) -> None:
        await self.r.set(key, json.dumps(value, ensure_ascii=False), ex=ttl_seconds)

    async def close(self) -> None:
        await self.r.aclose()