from __future__ import annotations

import asyncio
import hashlib
from typing import Optional

from app.config import settings
from app.services.cache.redis_cache import RedisCache
from app.services.mws_service import MWSClient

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
                return cached

        vec = await self.mws_client.get_embedding(text=text, model=settings.MWS_SETTINGS.EMBEDDING_MODEL)

        if self.cache:
            await self.cache.set_json(self._key(text), vec, ttl_seconds=3600)

        return vec

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        normalized: list[str] = []
        for i, text in enumerate(texts):
            t = text.strip()
            if not t:
                raise ValueError(f"empty text for embedding at index {i}")
            normalized.append(t)

        results: list[list[float] | None] = [None] * len(normalized)
        missing_indices: list[int] = []

        if self.cache:
            cached_values = await asyncio.gather(
                *(self.cache.get_json(self._key(text)) for text in normalized)
            )
            for i, cached in enumerate(cached_values):
                if isinstance(cached, list) and cached:
                    results[i] = cached
                else:
                    missing_indices.append(i)
        else:
            missing_indices = list(range(len(normalized)))

        if missing_indices:
            missing_texts = [normalized[i] for i in missing_indices]

            try:
                fetched_vectors = await self.mws_client.get_embeddings(
                    texts=missing_texts,
                    model=settings.MWS_SETTINGS.EMBEDDING_MODEL,
                )
            except Exception:
                # Fallback для провайдеров, где батч endpoint недоступен
                fetched_vectors = await asyncio.gather(
                    *(
                        self.mws_client.get_embedding(
                            text=text,
                            model=settings.MWS_SETTINGS.EMBEDDING_MODEL,
                        )
                        for text in missing_texts
                    )
                )

            if len(fetched_vectors) != len(missing_indices):
                raise RuntimeError(
                    f"Batch embeddings mismatch: expected {len(missing_indices)} got {len(fetched_vectors)}"
                )

            cache_tasks = []
            for pos, vec in zip(missing_indices, fetched_vectors):
                results[pos] = vec
                if self.cache:
                    cache_tasks.append(
                        self.cache.set_json(self._key(normalized[pos]), vec, ttl_seconds=3600)
                    )

            if cache_tasks:
                await asyncio.gather(*cache_tasks)

        if any(vec is None for vec in results):
            raise RuntimeError("Failed to compute embeddings for all inputs")

        return [vec for vec in results if vec is not None]
