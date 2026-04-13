# pipelines/app/services/memory/memory_service.py
from __future__ import annotations

import uuid
import logging
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.embeddings.embedding_service import EmbeddingService
from app.services.memory.memory_repo import MemoryRepo
from app.services.vector.qdrant_store import QdrantStore
from app.services.cache.redis_cache import RedisCache

logger = logging.getLogger(__name__)

class MemoryService:
    def __init__(
        self,
        *,
        repo: MemoryRepo,
        vectors: QdrantStore,
        embedder: EmbeddingService,
        cache: Optional[RedisCache] = None,
    ) -> None:
        self.repo = repo
        self.vectors = vectors
        self.embedder = embedder
        self.cache = cache

    async def save_fact(
        self,
        session: AsyncSession,
        *,
        user_id: str,
        text: str,
        source: str = "auto",
        kind: str = "fact",
        metadata: dict[str, Any] | None = None,
    ) -> str:
        text = text.strip()
        if not text:
            raise ValueError("empty fact")

        fact = await self.repo.upsert_fact(
            session,
            user_id=user_id,
            text=text,
            source=source,
            kind=kind,
            metadata=metadata or {},
        )

        # flush нужен чтобы получить fact.id (и переиспользовать как point_id)
        await session.flush()

        vec = await self.embedder.embed(text)

        # point_id стабилен и равен факту в Postgres => нет “сирот” при дедупе
        point_id = str(fact.id)

        await self.vectors.upsert(
            point_id=point_id,
            user_id=user_id,
            vector=vec,
            payload={"kind": kind, "source": source},
        )

        return point_id

    async def retrieve_relevant_facts(
        self,
        session: AsyncSession,
        *,
        user_id: str,
        query: str,
        limit: int = 5,
    ) -> list[str]:
        query = query.strip()
        if not query:
            return []

        cache_key = f"mem:{user_id}:{hash(query)}:{limit}"
        if self.cache:
            cached = await self.cache.get_json(cache_key)
            if isinstance(cached, list):
                return [str(x) for x in cached]

        qv = await self.embedder.embed(query)
        hits = await self.vectors.search(user_id=user_id, query_vector=qv, limit=limit)

        # берём point.id в порядке релевантности
        ids_ranked: list[str] = []
        for h in hits:
            pid = str(h.id)
            # проверяем что это UUID (и логируем, если нет)
            try:
                uuid.UUID(pid)
                ids_ranked.append(pid)
            except Exception:
                logger.warning("Qdrant returned non-UUID point id: %r payload=%r", pid, getattr(h, "payload", None))

        facts = await self.repo.get_by_ids(session, ids_ranked)
        fact_by_id = {str(f.id): f for f in facts}

        # сохраняем порядок rank
        result = [fact_by_id[i].text for i in ids_ranked if i in fact_by_id]

        if self.cache:
            await self.cache.set_json(cache_key, result, ttl_seconds=120)

        return result