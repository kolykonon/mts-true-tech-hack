from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.services.db.models import Document, DocumentChunk


class DocumentRepo:
    async def create_document(
        self,
        session: AsyncSession,
        *,
        user_id: str,
        filename: str,
        content_type: str,
        size_bytes: int,
    ) -> Document:
        doc = Document(
            user_id=user_id,
            filename=filename,
            content_type=content_type,
            size_bytes=size_bytes,
        )
        session.add(doc)
        await session.flush()  # чтобы получить doc.id
        return doc

    async def add_chunks(
        self,
        session: AsyncSession,
        *,
        document_id: uuid.UUID,
        user_id: str,
        texts: list[str],
    ) -> list[DocumentChunk]:
        chunks = [
            DocumentChunk(
                document_id=document_id,
                user_id=user_id,
                chunk_index=i,
                text=text,
            )
            for i, text in enumerate(texts)
        ]
        session.add_all(chunks)
        await session.flush()
        return chunks

    async def get_document(
        self, session: AsyncSession, *, document_id: uuid.UUID, user_id: str
    ) -> Document | None:
        return await session.scalar(
            select(Document)
            .where(
                Document.id == document_id,
                Document.user_id == user_id,
                Document.is_deleted.is_(False),
            )
            .options(selectinload(Document.chunks))
        )

    async def list_user_documents(
        self, session: AsyncSession, user_id: str
    ) -> list[Document]:
        rows = await session.scalars(
            select(Document).where(
                Document.user_id == user_id,
                Document.is_deleted.is_(False),
            )
        )
        return list(rows.all())

    async def soft_delete_document(
        self, session: AsyncSession, document_id: uuid.UUID, user_id: str
    ) -> bool:
        doc = await session.scalar(
            select(Document).where(
                Document.id == document_id,
                Document.user_id == user_id,
            )
        )
        if not doc:
            return False
        doc.is_deleted = True
        return True

    async def get_chunks_by_ids(
        self, session: AsyncSession, *, ids: list[uuid.UUID], user_id: str
    ) -> list[DocumentChunk]:
        if not ids:
            return []
        rows = await session.scalars(
            select(DocumentChunk).where(
                DocumentChunk.id.in_(ids),
                DocumentChunk.user_id == user_id,
            )
        )
        return list(rows.all())
