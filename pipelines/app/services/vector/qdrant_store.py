from __future__ import annotations

import logging
from typing import Any

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

logging.basicConfig(level=logging.INFO)


class QdrantStore:
    def __init__(
        self,
        url: str,
        collection: str,
        docs_collection: str | None = None,
    ) -> None:
        self.client = AsyncQdrantClient(url=url)
        self.collection = collection
        self.docs_collection = docs_collection or f"{collection}_docs"
        self.logger = logging.getLogger(f"{__name__}.qdrant_store")

    async def ensure_collections(self, vector_size: int) -> None:
        await self._ensure_one(self.collection, vector_size)
        await self._ensure_one(self.docs_collection, vector_size)

    async def _ensure_one(self, name: str, vector_size: int) -> None:
        try:
            await self.client.get_collection(name)
        except Exception as exc:
            if "doesn't exist" not in str(exc).lower() and "not found" not in str(exc).lower():
                raise
            await self.client.create_collection(
                collection_name=name,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )
            self.logger.info("Created Qdrant collection: %s", name)

    async def upsert_memory(
        self, *, point_id: str, user_id: str, vector: list[float], payload: dict[str, Any]
    ) -> None:
        await self.ensure_collection(vector_size=len(vector))
        await self.client.upsert(
            collection_name=self.collection,
            points=[
                PointStruct(id=point_id, vector=vector, payload={"user_id": user_id, **payload})
            ],
        )

    async def _search_points(
        self,
        *,
        collection_name: str,
        query_vector: list[float],
        query_filter: Filter,
        limit: int,
        with_payload: bool = True,
        score_threshold: float | None = None,
    ) -> list[Any]:
        if hasattr(self.client, "search"):
            result = await self.client.search(
                collection_name=collection_name,
                query_vector=query_vector,
                query_filter=query_filter,
                limit=limit,
                with_payload=with_payload,
                score_threshold=score_threshold,
            )
            return list(result)

        if hasattr(self.client, "query_points"):
            result = await self.client.query_points(
                collection_name=collection_name,
                query=query_vector,
                query_filter=query_filter,
                limit=limit,
                with_payload=with_payload,
                score_threshold=score_threshold,
            )
            points = getattr(result, "points", None)
            if points is not None:
                return list(points)
            if isinstance(result, dict):
                if "points" in result:
                    return list(result["points"])
                if "result" in result and isinstance(result["result"], list):
                    return list(result["result"])
            if isinstance(result, list):
                return result

        raise RuntimeError(
            "Qdrant client does not support vector search API (missing search/query_points)"
        )

    async def search_memory(self, *, user_id: str, query_vector: list[float], limit: int):
        await self.ensure_collection(vector_size=len(query_vector))
        return await self._search_points(
            collection_name=self.collection,
            query_vector=query_vector,
            query_filter=Filter(
                must=[FieldCondition(key="user_id", match=MatchValue(value=user_id))]
            ),
            limit=limit,
            with_payload=True,
        )

    async def upsert_chunk(
        self,
        *,
        point_id: str,
        user_id: str,
        document_id: str,
        filename: str,
        chunk_index: int,
        vector: list[float],
        text: str,
    ) -> None:
        await self.client.upsert(
            collection_name=self.docs_collection,
            points=[
                PointStruct(
                    id=point_id,
                    vector=vector,
                    payload={
                        "user_id": user_id,
                        "document_id": document_id,
                        "filename": filename,
                        "chunk_index": chunk_index,
                        "text": text,
                        "chunk_id": point_id,
                    },
                )
            ],
        )

    async def search_chunks(
        self,
        *,
        user_id: str,
        query_vector: list[float],
        limit: int,
        document_id: str | None = None,
    ):
        must_conditions = [FieldCondition(key="user_id", match=MatchValue(value=user_id))]

        if document_id:
            must_conditions.append(
                FieldCondition(key="document_id", match=MatchValue(value=document_id))
            )

        return await self._search_points(
            collection_name=self.docs_collection,
            query_vector=query_vector,
            query_filter=Filter(must=must_conditions),
            limit=limit,
            with_payload=True,
            score_threshold=0.0,
        )

    # Backward-compatible memory API aliases used by memory_service.py
    async def ensure_collection(self, vector_size: int) -> None:
        await self._ensure_one(self.collection, vector_size)

    async def upsert(
        self,
        *,
        point_id: str,
        user_id: str,
        vector: list[float],
        payload: dict[str, Any],
    ) -> None:
        await self.upsert_memory(
            point_id=point_id,
            user_id=user_id,
            vector=vector,
            payload=payload,
        )

    async def search(
        self,
        *,
        user_id: str,
        query_vector: list[float],
        limit: int,
    ):
        return await self.search_memory(
            user_id=user_id,
            query_vector=query_vector,
            limit=limit,
        )

    async def delete_document_chunks(self, *, document_id: str) -> None:
        """Удаляет все векторы документа при soft/hard delete."""
        from qdrant_client.models import FilterSelector
        await self.client.delete(
            collection_name=self.docs_collection,
            points_selector=FilterSelector(
                filter=Filter(
                    must=[FieldCondition(key="document_id", match=MatchValue(value=document_id))]
                )
            ),
        )

    async def close(self) -> None:
        await self.client.close()
