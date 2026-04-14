#!/usr/bin/env python3
"""
Pytest-compatible integration smoke test for Memory stack.
Run inside the pipelines container with the project mounted at /app:

  docker compose exec -T pipelines poetry run pytest /app/app/tests/test_integration_pytest.py -q

This test runs synchronously by executing the async flow with asyncio.run(), so pytest-asyncio is NOT required.
"""
import sys
import os
import asyncio
import httpx

# Ensure repository root (/app) is importable so `app` package resolves
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.config import settings
from app.services.db.session import Database
from app.services.memory.memory_repo import MemoryRepo
from app.services.cache.redis_cache import RedisCache
from app.services.vector.qdrant_store import QdrantStore
from app.services.memory.memory_service import MemoryService
from sqlalchemy import select
from app.services.db.models import MemoryFact


def _dummy_vector():
    return [0.01, 0.02, 0.03, 0.04]

class DummyEmbedder:
    async def embed(self, text: str):
        return _dummy_vector()


async def _run_flow():
    db = Database()
    repo = MemoryRepo()
    cache = RedisCache()

    qdrant_url = getattr(settings.DB_SETTINGS, 'QDRANT_URL', None) or 'http://qdrant:6333'
    collection = getattr(settings.DB_SETTINGS, 'QDRANT_COLLECTION', None) or 'user_memory'
    qdrant = QdrantStore(url=qdrant_url, collection=collection)

    # Ensure collection exists for our small test vector
    await qdrant.ensure_collection(vector_size=len(_dummy_vector()))

    svc = MemoryService(repo=repo, vectors=qdrant, embedder=DummyEmbedder(), cache=cache)

    # save a new fact
    async with db.session() as s:
        pid = await svc.save_fact(s, user_id='pytest-itest', text='Pytest integration fact', source='itest', kind='note', metadata={'tag':'pytest'})
        # verify that a row exists in Postgres for the saved id
        rows = (await s.scalars(select(MemoryFact).where(MemoryFact.id == pid))).all()
        assert len(rows) >= 1, 'expected at least one Postgres row for the saved fact'

    # verify qdrant has at least one point for the user (use scroll endpoint)
    scroll_url = f"{qdrant_url.rstrip('/')}/collections/{collection}/points/scroll"
    async with httpx.AsyncClient() as client_http:
        resp = await client_http.post(scroll_url, json={"filter": {"must": [{"key": "user_id", "match": {"value": "pytest-itest"}}]}})
        resp.raise_for_status()
        data = resp.json()
        pts = data.get('result') or data.get('points') or []
        assert len(pts) >= 1, 'expected at least one point in Qdrant for pytest-itest'

    # Redis cache for search should be empty (we didn't trigger cache write for search in this flow)
    cache_key = f"mem:pytest-itest:{hash('Pytest integration fact')}:5"
    cached = await cache.get_json(cache_key)
    # not strict: can be None or list
    assert cached is None or isinstance(cached, list)

    # cleanup / close clients
    await cache.close()
    await qdrant.close()
    await db.dispose()


def test_integration_smoke():
    """Synchronous pytest entrypoint that runs the async smoke flow."""
    asyncio.run(_run_flow())
