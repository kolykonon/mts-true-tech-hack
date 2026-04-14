from __future__ import annotations

import hashlib
from typing import Optional

from app.config import settings
from app.services.cache.redis_cache import RedisCache
from app.services.mws_client import MWSClient

class EmbeddingService:
    def __init__(self, cache: Optional[RedisCache] = None) -> None:
        self.cache = cache
        self.mws_client = MWSClient()

    def _key(self, text: str) -> str:
        h = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return f"emb:{settings.MWS_SETTINGS.EMBEDDING_MODEL}:{h}"

    async def embed(self, text: str) -> list[float]:
        text = text.strip()
        if not text:
            raise ValueError("empty text for embedding")

        if self.cache:
            cached = await self.cache.get_json(self._key(text))
            if isinstance(cached, list) and cached:
                return cached  # type: ignore[return-value]

        vec = await self.mws_client.get_embedding(text=text, model=settings.MWS_SETTINGS.EMBEDDING_MODEL)

        if self.cache:
            await self.cache.set_json(self._key(text), vec, ttl_seconds=3600)

        return vec