---
title: Память — Сервисы и Хранилища
date: 2026-04-13
tags: [memory, db, embeddings, redis, qdrant, docs]
status: draft
---

> [!info]
> Эта заметка подробно документирует реализацию подсистемы памяти проекта: кеш Redis, транзакционные таблицы в Postgres, репозиторий памяти, сервис памяти, эмбеддинги и векторное хранилище (Qdrant).
>
> Ссылка на архитектуру: [[02-Architecture/AI Workspace Architecture]]
>

Краткое содержание

- Цель: описать код в pipelines/app/services/{cache,db,embeddings,memory,vector} — как он работает, контракты, пограничные случаи и рекомендации по эксплуатации.
- Аудитория: backend-разработчики, devops-инженеры, тестировщики.

> [!warning]
> Это техническая заметка. Перед любыми правками убедитесь, что вы понимаете последствия на runtime (URL-строки для БД/Redis/Qdrant, lifecycle HTTP-клиентов).


=== Архитектурный обзор ===

Состав подсистемы памяти:

- RedisCache — короткоживущий кеш для результатов поиска и эмбеддингов (TTL).
- Postgres (SQLAlchemy) — транзакционное хранилище фактов (таблица memory_facts).
- MemoryRepo — репозиторий для CRUD операций над фактами.
- MemoryService — бизнес-логика: создание/дедупликация фактов, запись в векторное хранилище, извлечение релевантных фактов.
- EmbeddingService — получение эмбеддингов (через MWS client) и опциональное кеширование в Redis.
- QdrantStore — асинхронный адаптер к qdrant для хранения/поиска векторов.
- MWSClient — HTTP клиент к модельному шлюзу (MWS) для эмбеддингов, chat, image, ASR и т.д.

Связь: MemoryService использует MemoryRepo (Postgres), EmbeddingService (эмбеддинги), QdrantStore (векторные операции) и RedisCache (кеш).


=== Конфигурация и требования ===

> [!info]
> Переменные окружения и настройки находятся в `pipelines/app/config.py` — убедитесь, что URL для БД и Redis имеют правильные схемы (postgresql+asyncpg://, redis://). Подробнее в [[05-DevOps/Deployment and Runbook]].

Ключевые настройки:
- settings.DB_SETTINGS.pg_url — DSN для SQLAlchemy (должен быть с схемой `postgresql+asyncpg://`)
- settings.DB_SETTINGS.redis_url — DSN для redis.from_url (должен быть с `redis://`)
- settings.MWS_SETTINGS.EMBEDDING_MODEL — модель для эмбеддингов
- settings.DB_SETTINGS.QDRANT_URL / QDRANT_COLLECTION — для Qdrant


=== Код — кеш: RedisCache ===

> [!info]
> Файл: pipelines/app/services/cache/redis_cache.py

```py
import json
from typing import Any
import redis.asyncio as redis

from app.config import settings

class RedisCache:
    def __init__(self) -> None:
        # Ожидается полный URL: redis://user:pass@host:port/db
        self.r = redis.from_url(settings.DB_SETTINGS.redis_url, decode_responses=True)

    async def get_json(self, key: str) -> Any | None:
        val = await self.r.get(key)
        return None if val is None else json.loads(val)

    async def set_json(self, key: str, value: Any, ttl_seconds: int) -> None:
        await self.r.set(key, json.dumps(value, ensure_ascii=False), ex=ttl_seconds)

    async def close(self) -> None:
        await self.r.aclose()
```

Пояснения:
- Redis используется как простой JSON-кеш — методы ожидают сериализуемые объекты.
- TTL управляется вызывающим кодом (например, EmbeddingService ставит 3600s, MemoryService — 120s).
- Метод close() очищает соединение — вызвать при shutdown.

Риски/заметки:
- redis.from_url требует корректного URL со схемой и экранированием спецсимволов в пароле (см. ниже про config).
- Для массового удаления кеша (инвалидации по шаблону) реализация отсутствует — можно расширить, но это дорого по операциям (SCAN).


=== Код — DB: Declarative base и модели ===

> [!info]
> Файлы: pipelines/app/services/db/base.py, models.py

Ключевой ORM-модель — MemoryFact:

```py
from sqlalchemy import Boolean, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.services.db.base import Base

class MemoryFact(Base):
    __tablename__ = "memory_facts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[str] = mapped_column(String(128), index=True)

    text: Mapped[str] = mapped_column(Text)
    text_hash: Mapped[str] = mapped_column(String(64), index=True)

    source: Mapped[str] = mapped_column(String(32), default="auto")
    kind: Mapped[str] = mapped_column(String(32), default="fact")

    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)

    # В БД колонка называется metadata, но в коде — meta
    meta: Mapped[dict] = mapped_column("metadata", JSONB, default=dict)

    created_at: Mapped[object] = mapped_column(server_default=func.now())
    updated_at: Mapped[object] = mapped_column(server_default=func.now(), onupdate=func.now())

    __table_args__ = (
        UniqueConstraint("user_id", "text_hash", name="uq_memory_user_text_hash"),
    )
```

Пояснения:
- Используется JSONB для хранения meta/metadata — гибкий key/value для фактов.
- Наличие уникального ограничения (user_id + text_hash) обеспечивает дедупликацию на уровне БД.
- created_at/updated_at управляются на стороне Postgres через server_default/ onupdate.


=== Код — DB session / engine ===

> [!info]
> Файл: pipelines/app/services/db/session.py

```py
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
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
        await self.engine.dispose()
```

Пояснения:
- Ожидается полноценный DSN в `settings.DB_SETTINGS.pg_url`, например: `postgresql+asyncpg://user:pass@host:5432/dbname`.
- Database.session() — асинхронный contextmanager, автоматически выполняет commit/rollback.


=== Код — репозиторий памяти (MemoryRepo) ===

> [!info]
> Файл: pipelines/app/services/memory/memory_repo.py

```py
import hashlib
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.db.models import MemoryFact

def sha256_norm(text: str) -> str:
    norm = " ".join(text.strip().split()).lower()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()

class MemoryRepo:
    async def upsert_fact(self, session: AsyncSession, *, user_id: str, text: str, source: str, kind: str, metadata: dict) -> MemoryFact:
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
```

Пояснения:
- upsert_fact: сначала ищет факт по hash текста и user_id. Если найден — обновляет мета/поля и возвращает ссылку на объект (без commit).
- При новом факте — создаёт ORM объект и добавляет в сессию (flush/commit должен вызвать вызывающий код).
- sha256_norm: нормализация текста (сжатие пробелов и lowercase) перед хешированием для дедупа.

Ограничения:
- get_by_ids принимает список строк (UUID представленных как str) — SQLAlchemy обычно способен привести их, но лучше передавать UUID объекты.


=== Код — EmbeddingService ===

> [!info]
> Файл: pipelines/app/services/embeddings/embedding_service.py

```py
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
                return cached

        vec = await self.mws_client.get_embedding(text=text, model=settings.MWS_SETTINGS.EMBEDDING_MODEL)

        if self.cache:
            await self.cache.set_json(self._key(text), vec, ttl_seconds=3600)

        return vec
```

Пояснения:
- Сначала проверяется кеш по хэшу текста (ключ содержит модель для атомарного кешинга по модели).
- Если кеш пустой — вызывается MWSClient.get_embedding.
- EmbeddingService владеет MWSClient как независимым экземпляром.

Риски:
- Массив эмбеддингов может быть большим; кеширование хранит весь вектор в Redis как JSON — учитывать память.


=== Код — QdrantStore (векторная БД) ===

> [!info]
> Файл: pipelines/app/services/vector/qdrant_store.py

```py
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue

class QdrantStore:
    def __init__(self, url: str, collection: str) -> None:
        self.client = AsyncQdrantClient(url=url)
        self.collection = collection

    async def ensure_collection(self, vector_size: int) -> None:
        try:
            await self.client.get_collection(self.collection)
        except Exception:
            await self.client.create_collection(
                collection_name=self.collection,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )

    async def upsert(self, *, point_id: str, user_id: str, vector: list[float], payload: dict) -> None:
        await self.client.upsert(
            collection_name=self.collection,
            points=[PointStruct(id=point_id, vector=vector, payload={"user_id": user_id, **payload})],
        )

    async def search(self, *, user_id: str, query_vector: list[float], limit: int):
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
```

Пояснения:
- Qdrant коллекция должна быть создана заранее или через ensure_collection.
- point_id в нашем стеке — строковое представление UUID факта (str(fact.id)) — это помогает отслеживать связь между Postgres-фактом и вектором.
- Поиск фильтруется по user_id, чтобы изолировать данные пользователя.


=== Код — MemoryService (высокий уровень) ===

> [!info]
> Файл: pipelines/app/services/memory/memory_service.py

```py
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
    def __init__(self, *, repo: MemoryRepo, vectors: QdrantStore, embedder: EmbeddingService, cache: Optional[RedisCache] = None) -> None:
        self.repo = repo
        self.vectors = vectors
        self.embedder = embedder
        self.cache = cache

    async def save_fact(self, session: AsyncSession, *, user_id: str, text: str, source: str = "auto", kind: str = "fact", metadata: dict[str, Any] | None = None) -> str:
        text = text.strip()
        if not text:
            raise ValueError("empty fact")

        fact = await self.repo.upsert_fact(session, user_id=user_id, text=text, source=source, kind=kind, metadata=metadata or {})

        # flush нужен чтобы получить fact.id (и переиспользовать как point_id)
        await session.flush()

        vec = await self.embedder.embed(text)

        # point_id стабилен и равен факту в Postgres => нет “сирот” при дедупе
        point_id = str(fact.id)

        await self.vectors.upsert(point_id=point_id, user_id=user_id, vector=vec, payload={"kind": kind, "source": source})

        return point_id

    async def retrieve_relevant_facts(self, session: AsyncSession, *, user_id: str, query: str, limit: int = 5) -> list[str]:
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

        ids_ranked: list[str] = []
        for h in hits:
            pid = str(h.id)
            try:
                uuid.UUID(pid)
                ids_ranked.append(pid)
            except Exception:
                logger.warning("Qdrant returned non-UUID point id: %r payload=%r", pid, getattr(h, "payload", None))

        facts = await self.repo.get_by_ids(session, ids_ranked)
        fact_by_id = {str(f.id): f for f in facts}

        result = [fact_by_id[i].text for i in ids_ranked if i in fact_by_id]

        if self.cache:
            await self.cache.set_json(cache_key, result, ttl_seconds=120)

        return result
```

Пояснения:
- save_fact: порядoк операций — upsert в Postgres (дедупа), session.flush() для получения id, генерирование/извлечение вектора и upsert в Qdrant с point_id == fact.id.
- retrieve_relevant_facts: генерирует embedding запроса, ищет в Qdrant, сопоставляет найденные point_id с фактами в Postgres и возвращает тексты в порядке релевантности.
- Кеширование результатов поиска — опционально через RedisCache.


=== Код — MWSClient (замечания по lifecycle) ===

> [!info]
> Файл: pipelines/app/services/mws_client.py

Ключевые изменения/заметки:
- MWSClient держит один httpx.AsyncClient в self.client и не закрывает его внутри каждого метода. Добавлен метод close() для shutdown.
- Вызовы к endpoints выполняются через self.client.post/get и для стриминга используется self.client.stream(...).

```py
class MWSClient:
    def __init__(self):
        self.client = httpx.AsyncClient(timeout=30.0)
        self.url = settings.MWS_SETTINGS.MWS_BASE_URL

    @property
    def _auth_header(self):
        return {"Authorization": f"Bearer {settings.MWS_SETTINGS.MWS_API_KEY}"} if settings.MWS_SETTINGS.MWS_API_KEY else {}

    async def get_embedding(self, text: str, model: str = settings.MWS_SETTINGS.EMBEDDING_MODEL) -> list[float]:
        payload = {"model": model, "input": text}
        response = await self.client.post(f"{self.url}/embeddings", headers=self._auth_header, json=payload)
        response.raise_for_status()
        data = response.json()
        return data["data"][0]["embedding"]

    async def close(self) -> None:
        await self.client.aclose()
```

Рекомендации:
- В lifecycle приложения (FastAPI startup/shutdown) зарегистрировать вызов mws_client.close() чтобы корректно закрыть соединения.


=== Взаимодействие компонентов: типичный сценарий ===

1. API получает вход от пользователя (текст, файл, голос).
2. Orchestrator/Router вызывает MemoryService.save_fact(...) для явного сохранения фактов или MemoryService.auto_extract...
3. MemoryRepo.upsert_fact() выполняет дедупа в транзакции Postgres.
4. После flush() MemoryService получает fact.id и вызывает EmbeddingService.embed(text).
5. EmbeddingService запрашивает эмбеддинг у MWS (с кешем Redis) и возвращает вектор.
6. MemoryService.upsert() в Qdrant с point_id == fact.id и payload, содержащим memory_id и метаданные.
7. При запросе retrieve_relevant_facts сервис делает обратный поиск: embed(query) -> qdrant.search -> получить point_id -> load facts из Postgres -> вернуть тексты.


=== Ошибки, риски и рекомендации ===

> [!warning]
> Конфигурация DSN должна быть корректна: `pg_url` должен иметь схему `postgresql+asyncpg://`; `redis_url` — `redis://`.

- Синхронизация point_id: в реализации point_id = str(fact.id) — хорошая практика (не будет «сирот»), но требует, чтобы Qdrant point id был строкой и совпадал с форматом UUID.
- Кэширование эмбеддингов в Redis экономит запросы, но может требовать контроля памяти.
- При дедупа фактов старые векторы в Qdrant не удаляются автоматически — но поскольку point_id == fact.id, upsert перезапишет вектор для того же id.
- MWSClient должен быть закрыт при завершении процесса (см. recommendation выше).


=== Тестирование и отладка ===

- Unit tests:
  - MemoryRepo.upsert_fact: проверить сценарии вставки и обновления (existing vs new).
  - MemoryService.save_fact: mock EmbeddingService и QdrantStore; проверить, что upsert в repo и vectors вызывается.
  - EmbeddingService.embed: mock RedisCache и MWSClient to assert caching behavior.

- Integration smoke test:
  - Запустить docker-compose с postgres+pgvector+redis+qdrant; выполнить быстрый сценарий: save_fact -> retrieve_relevant_facts.


=== Следующие шаги / possible improvements ===

- Добавить метрики (Prometheus) на latency вызовов MWS, Qdrant, Postgres, cache hit/miss.
- Добавить TTL/retention политики для memory_facts и/или фоновые задачи по очистке старых/неиспользуемых фактов.
- Улучшить инвалидацию кеша (например, использовать versioning keys для user memory вместо wildcard deletions).
- Документировать окружение (переменные) в [[05-DevOps/Deployment and Runbook]].


> [!todo]
> - Провести ревью DSN в config и привести к `postgresql+asyncpg://` и `redis://` формату.
> - Зарегистрировать mws_client.close() в shutdown хендлере приложения.


Связанные заметки

- [[02-Architecture/AI Workspace Architecture]]
- [[04-Implementation/Implementation Plan]]
- [[05-DevOps/Deployment and Runbook]]


> [!success]
> Заметка создана: для внесения изменений в код или дополнений — редактируй дочерние заметки или оставляй комментарии здесь.
