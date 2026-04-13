# pipelines/app/services/vector/qdrant_store.py
from __future__ import annotations

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    VectorParams,
    PointStruct,
    Filter,
    FieldCondition,
    MatchValue,
)

class QdrantStore:
    def __init__(self, url: str, collection: str) -> None:
        self.client = AsyncQdrantClient(url=url)
        self.collection = collection

    async def ensure_collection(self, vector_size: int) -> None:
        # простой способ: пробуем получить коллекцию, если нет — создаём
        try:
            await self.client.get_collection(self.collection)
        except Exception:
            await self.client.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )

    async def upsert(
        self,
        *,
        point_id: str,              # будем использовать UUID как str
        user_id: str,
        vector: list[float],
        payload: dict,
    ) -> None:
        await self.client.upsert(
            collection_name=self.collection,
            points=[PointStruct(id=point_id, vector=vector, payload={"user_id": user_id, **payload})],
        )

    async def search(
        self,
        *,
        user_id: str,
        query_vector: list[float],
        limit: int,
    ):
        flt = Filter(must=[FieldCondition(key="user_id", match=MatchValue(value=user_id))])
        return await self.client.search(
            collection_name=self.collection,
            query_vector=query_vector,
            query_filter=flt,
            limit=limit,
            with_payload=True,
        )

    async def close(self) -> None:
        await self.client.close()