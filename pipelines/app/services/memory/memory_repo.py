# pipelines/app/services/memory/memory_repo.py
from __future__ import annotations

import hashlib
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.db.models import MemoryFact

def sha256_norm(text: str) -> str:
    norm = " ".join(text.strip().split()).lower()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()

class MemoryRepo:
    async def upsert_fact(
        self,
        session: AsyncSession,
        *,
        user_id: str,
        text: str,
        source: str,
        kind: str,
        metadata: dict,
    ) -> MemoryFact:
        h = sha256_norm(text)

        existing = await session.scalar(
            select(MemoryFact).where(
                MemoryFact.user_id == user_id,
                MemoryFact.text_hash == h,
            )
        )
        if existing:
            existing.is_deleted = False
            existing.kind = kind
            existing.source = source
            existing.meta = {**(existing.meta or {}), **(metadata or {})}
            return existing

        fact = MemoryFact(
            user_id=user_id,
            text=text,
            text_hash=h,
            source=source,
            kind=kind,
            meta=metadata or {},
        )
        session.add(fact)
        return fact

    async def get_by_ids(self, session: AsyncSession, ids: list[str]) -> list[MemoryFact]:
        if not ids:
            return []
        rows = (await session.scalars(select(MemoryFact).where(MemoryFact.id.in_(ids)))).all()
        return [r for r in rows if not r.is_deleted]