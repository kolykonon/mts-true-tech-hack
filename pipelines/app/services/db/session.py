# pipelines/app/services/db/session.py
from __future__ import annotations

from contextlib import asynccontextmanager
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

class Database:
    def __init__(self) -> None:
        if not settings.DATABASE_URL:
            raise RuntimeError("DATABASE_URL is not set")
        self.engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
        self.sessionmaker = async_sessionmaker(self.engine, expire_on_commit=False)

    @asynccontextmanager
    async def session(self) -> AsyncSession:
        async with self.sessionmaker() as s:
            try:
                yield s
                await s.commit()
            except Exception:
                await s.rollback()
                raise