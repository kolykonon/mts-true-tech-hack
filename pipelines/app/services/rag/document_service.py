from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.embeddings.embedding_service import EmbeddingService
from app.services.rag.document_repo import DocumentRepo
from app.services.vector.qdrant_store import QdrantStore
from app.services.rag.chunker import TextChunker

logging.basicConfig(level=logging.INFO)

RELEVANCE_THRESHOLD = 0.65


@dataclass
class RetrievedChunk:
    text: str
    filename: str
    chunk_index: int
    score: float
    document_id: str


class DocumentService:
    def __init__(
        self,
        *,
        repo: DocumentRepo,
        vectors: QdrantStore,
        embedder: EmbeddingService,
        chunker: TextChunker,
    ) -> None:
        self.repo = repo
        self.vectors = vectors
        self.embedder = embedder
        self.chunker = chunker
        self.logger = logging.getLogger(f"{__name__}.DocumentService")

    # ── индексация ────────────────────────────────────────────────────────

    async def index_document(
        self,
        session: AsyncSession,
        *,
        user_id: str,
        filename: str,
        content_type: str,
        text: str,              # уже распарсенный текст (из parser.py)
    ) -> uuid.UUID:
        """
        Сохраняет документ в Postgres, нарезает на чанки,
        векторизует каждый чанк и кладёт в Qdrant.
        Возвращает document_id.
        """
        # 1) создаём документ в Postgres
        doc = await self.repo.create_document(
            session,
            user_id=user_id,
            filename=filename,
            content_type=content_type,
            size_bytes=len(text.encode("utf-8")),
        )

        # 2) нарезаем на чанки
        chunks_text = self.chunker.split(text)

        if not chunks_text:
            self.logger.warning("Document %s produced 0 chunks (empty text?)", filename)
            return doc.id

        self.logger.info("Indexing %s: %d chunks", filename, len(chunks_text))

        # 3) сохраняем чанки в Postgres
        db_chunks = await self.repo.add_chunks(
            session,
            document_id=doc.id,
            user_id=user_id,
            texts=chunks_text,
        )

        # 4) векторизуем и кладём в Qdrant
        vectors = await self.embedder.embed_batch([chunk.text for chunk in db_chunks])
        if not vectors:
            raise RuntimeError(f"Document indexing failed for '{filename}': no embeddings generated")
        if len(vectors) != len(db_chunks):
            raise RuntimeError(
                f"Document indexing failed for '{filename}': embeddings count mismatch "
                f"(chunks={len(db_chunks)} vectors={len(vectors)})"
            )
        await self.vectors.ensure_collections(vector_size=len(vectors[0]))

        failed_chunks: list[int] = []
        for db_chunk, vector in zip(db_chunks, vectors):
            try:
                await self.vectors.upsert_chunk(
                    point_id=db_chunk.id.hex,    # uuid как hex строка
                    user_id=user_id,
                    document_id=str(doc.id),
                    filename=filename,
                    chunk_index=db_chunk.chunk_index,
                    vector=vector,
                    text=db_chunk.text,
                )
            except Exception:
                self.logger.exception(
                    "Failed to embed chunk %d of document %s", db_chunk.chunk_index, filename
                )
                failed_chunks.append(db_chunk.chunk_index)

        if failed_chunks:
            await self.vectors.delete_document_chunks(document_id=str(doc.id))
            raise RuntimeError(
                f"Document indexing failed for '{filename}': {len(failed_chunks)} chunk(s) failed"
            )

        self.logger.info("Indexed document %s (id=%s)", filename, doc.id)
        return doc.id

    # ── поиск (RAG retrieval) ─────────────────────────────────────────────

    async def retrieve_relevant_chunks(
        self,
        *,
        user_id: str,
        query: str,
        limit: int = 3,
        document_id: str | None = None,
        threshold: float = RELEVANCE_THRESHOLD,
    ) -> list[RetrievedChunk]:
        """
        Ищет релевантные чанки по смыслу запроса.

        document_id: если задан — ищем только в этом документе
                     (для явного вызова: "посмотри в файле zoo.pdf")
        threshold:   минимальный cosine similarity (0..1)
        """
        query = query.strip()
        if not query:
            return []

        query_vector = await self.embedder.embed(query)
        await self.vectors.ensure_collections(vector_size=len(query_vector))

        hits = await self.vectors.search_chunks(
            user_id=user_id,
            query_vector=query_vector,
            limit=limit,
            document_id=document_id,
        )

        results: list[RetrievedChunk] = []
        for hit in hits:
            score = hit.score or 0.0
            if score < threshold:
                continue

            payload = hit.payload or {}
            results.append(
                RetrievedChunk(
                    text=payload.get("text", ""),
                    filename=payload.get("filename", ""),
                    chunk_index=payload.get("chunk_index", 0),
                    score=score,
                    document_id=payload.get("document_id", ""),
                )
            )

        return results

    # ── удаление ──────────────────────────────────────────────────────────

    async def delete_document(
        self, session: AsyncSession, *, document_id: uuid.UUID, user_id: str
    ) -> bool:
        deleted = await self.repo.soft_delete_document(session, document_id, user_id)
        if deleted:
            await self.vectors.delete_document_chunks(document_id=str(document_id))
        return deleted

    # ── список документов пользователя ───────────────────────────────────

    async def list_documents(self, session: AsyncSession, *, user_id: str) -> list[dict[str, Any]]:
        docs = await self.repo.list_user_documents(session, user_id)
        return [
            {
                "id": str(d.id),
                "filename": d.filename,
                "content_type": d.content_type,
                "size_bytes": d.size_bytes,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in docs
        ]
