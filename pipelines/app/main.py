# app/main.py
from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.api.v1.router import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await _startup(app)
    yield
    await _shutdown(app)


async def _startup(app: FastAPI) -> None:
    from app.config import settings

    # ── Redis ─────────────────────────────────────────────────────────────
    from app.services.cache.redis_cache import RedisCache
    redis_cache = RedisCache()
    app.state.redis_cache = redis_cache

    # ── PostgreSQL ────────────────────────────────────────────────────────
    from app.services.db.session import Database
    db = Database()
    app.state.db = db

    # ── Qdrant ────────────────────────────────────────────────────────────
    from app.services.vector.qdrant_store import QdrantStore
    qdrant = QdrantStore(
        url=settings.DB_SETTINGS.QDRANT_URL,
        collection=settings.DB_SETTINGS.QDRANT_COLLECTION,
        docs_collection=settings.RAG_SETTINGS.QDRANT_DOCS_COLLECTION,
    )
    app.state.qdrant = qdrant

    # ── Embeddings ────────────────────────────────────────────────────────
    from app.services.embeddings.embedding_service import EmbeddingService
    embedder = EmbeddingService(cache=redis_cache)
    app.state.embedder = embedder

    # ── Memory ────────────────────────────────────────────────────────────
    from app.services.memory.memory_repo import MemoryRepo
    from app.services.memory.memory_service import MemoryService
    memory_service = MemoryService(
        repo=MemoryRepo(),
        vectors=qdrant,
        embedder=embedder,
        cache=redis_cache,
    )
    app.state.memory_service = memory_service

    # ── RAG (Documents) ───────────────────────────────────────────────────
    from app.services.rag.document_repo import DocumentRepo
    from app.services.rag.chunker import TextChunker
    from app.services.rag.document_service import DocumentService
    doc_service = DocumentService(
        repo=DocumentRepo(),
        vectors=qdrant,
        embedder=embedder,
        chunker=TextChunker(
            max_sentences=settings.RAG_SETTINGS.CHUNK_MAX_SENTENCES,
            overlap_sentences=settings.RAG_SETTINGS.CHUNK_OVERLAP_SENTENCES,
        ),
    )
    app.state.doc_service = doc_service

    # ── Web ───────────────────────────────────────────────────────────────
    from app.services.web.scraper import WebScraper
    from app.services.web.search import WebSearcher
    web_scraper = WebScraper(max_chars=4000)
    web_searcher = WebSearcher(default_max_results=3)
    app.state.web_scraper = web_scraper
    app.state.web_searcher = web_searcher

    # ── Orchestrator ──────────────────────────────────────────────────────
    from app.core.orchestrator import Orchestrator
    from app.core.router import Router
    from app.core.context import Context
    app.state.orchestrator = Orchestrator(
        router=Router(),
        context=Context(),
        memory_service=memory_service,
        doc_service=doc_service,
        web_scraper=web_scraper,
        web_searcher=web_searcher,
        db_session_factory=db.session,
        route_cache=redis_cache,
    )


async def _shutdown(app: FastAPI) -> None:
    # MWSClient закрываем через singleton
    from app.services.mws_service import mws_client
    await mws_client.close()

    # Qdrant
    if hasattr(app.state, "qdrant"):
        await app.state.qdrant.close()

    # PostgreSQL
    if hasattr(app.state, "db"):
        await app.state.db.dispose()

    # Redis
    if hasattr(app.state, "redis_cache"):
        await app.state.redis_cache.close()


app = FastAPI(
    title="Pipeline",
    version="1.0",
    description="OpenAI-like API",
    lifespan=lifespan,
)
app.include_router(router)


@app.get("/health")
def healthcheck():
    return {"status": "ok"}
