from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import settings


class Database:
    def __init__(self) -> None:
        if not settings.DB_SETTINGS.pg_url:
            raise RuntimeError("DATABASE_URL is not set in config")

        self.engine: AsyncEngine = create_async_engine(
            settings.DB_SETTINGS.pg_url,
            pool_pre_ping=True,
            echo=False,
        )
        self._sessionmaker: async_sessionmaker[AsyncSession] = async_sessionmaker(
            self.engine,
            expire_on_commit=False,
            class_=AsyncSession,
        )

    @asynccontextmanager
    async def session(self) -> AsyncGenerator[AsyncSession, None]:
        async with self._sessionmaker() as s:
            try:
                yield s
                await s.commit()
            except Exception:
                await s.rollback()
                raise

    async def dispose(self) -> None:
        """Закрыть все соединения при shutdown."""
        await self.engine.dispose()