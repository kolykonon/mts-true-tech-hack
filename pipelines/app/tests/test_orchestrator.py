from __future__ import annotations

import asyncio

from app.core.context import Context
from app.core.orchestrator import Orchestrator
from app.core.router import Router, TaskType


class FakeRouteCache:
    def __init__(self, stored: dict | None = None) -> None:
        self.stored = stored
        self.get_calls: list[str] = []
        self.set_calls: list[tuple[str, dict, int]] = []

    async def get_json(self, key: str):
        self.get_calls.append(key)
        return self.stored

    async def set_json(self, key: str, value, ttl_seconds: int) -> None:
        self.set_calls.append((key, value, ttl_seconds))
        self.stored = value


class FakeSession:
    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False


class FakeMemoryService:
    def __init__(self) -> None:
        self.saved: list[dict] = []

    async def retrieve_relevant_facts(self, session, *, user_id: str, query: str, limit: int = 5):
        return []

    async def save_fact(
        self,
        session,
        *,
        user_id: str,
        text: str,
        source: str = "auto",
        kind: str = "fact",
        metadata: dict | None = None,
    ) -> str:
        self.saved.append(
            {
                "user_id": user_id,
                "text": text,
                "source": source,
                "kind": kind,
                "metadata": metadata or {},
            }
        )
        return "point-id"


class FakeDocService:
    def __init__(self) -> None:
        self.calls = 0

    async def retrieve_relevant_chunks(self, **kwargs):
        self.calls += 1
        return []


class FakeScraper:
    def extract_urls(self, text: str):
        return []

    async def scrape(self, url: str):
        return None


class FakeSearcher:
    def __init__(self) -> None:
        self.calls = 0

    async def search(self, query: str):
        self.calls += 1
        return []


class TestOrchestratorRoutingState:
    def test_route_key_falls_back_to_first_message_id(self):
        key = Orchestrator._route_key(
            "user-1",
            {"messages": [{"id": "msg-001"}, {"id": "msg-002"}]},
        )

        assert key == "route:user-1:msg-001"

    def test_internal_openwebui_request_does_not_overwrite_route_state(self):
        cache = FakeRouteCache(stored={"task": "image_gen"})
        orchestrator = Orchestrator(
            router=Router(),
            context=Context(),
            memory_service=FakeMemoryService(),
            doc_service=FakeDocService(),
            web_scraper=FakeScraper(),
            web_searcher=FakeSearcher(),
            db_session_factory=lambda: FakeSession(),
            route_cache=cache,
        )

        body = {
            "model": "router",
            "messages": [
                {
                    "role": "user",
                    "id": "msg-100",
                    "content": "### Guidelines:\nPlease generate a title for this chat.",
                }
            ],
        }

        async def _run():
            result = await orchestrator.process("user-1", body)
            assert result["model"] == "Qwen3-235B-A22B-Instruct-2507-FP8"
            assert cache.set_calls == []

        asyncio.run(_run())

    def test_route_key_falls_back_to_user_last_when_ids_absent(self):
        key = Orchestrator._route_key(
            "user-1",
            {"messages": [{"role": "user", "content": "hello"}]},
        )
        assert key == "route:user-1:last"

    def test_persists_user_message_to_memory(self):
        cache = FakeRouteCache()
        memory = FakeMemoryService()
        docs = FakeDocService()
        searcher = FakeSearcher()
        orchestrator = Orchestrator(
            router=Router(),
            context=Context(),
            memory_service=memory,
            doc_service=docs,
            web_scraper=FakeScraper(),
            web_searcher=searcher,
            db_session_factory=lambda: FakeSession(),
            route_cache=cache,
        )

        body = {
            "model": "router",
            "messages": [
                {"role": "user", "id": "msg-200", "content": "Меня зовут Георгий, запомни это."},
            ],
        }

        async def _run():
            await orchestrator.process("user-1", body)
            assert len(memory.saved) == 1
            assert memory.saved[0]["text"] == "Меня зовут Георгий, запомни это."
            assert memory.saved[0]["source"] == "chat_user"
            assert docs.calls == 0
            assert searcher.calls == 0

        asyncio.run(_run())

    def test_runs_rag_and_web_search_only_on_explicit_triggers(self):
        cache = FakeRouteCache()
        memory = FakeMemoryService()
        docs = FakeDocService()
        searcher = FakeSearcher()
        orchestrator = Orchestrator(
            router=Router(),
            context=Context(),
            memory_service=memory,
            doc_service=docs,
            web_scraper=FakeScraper(),
            web_searcher=searcher,
            db_session_factory=lambda: FakeSession(),
            route_cache=cache,
        )

        body = {
            "model": "router",
            "messages": [
                {"role": "user", "id": "msg-300", "content": "Посмотри в файле и найди в интернете критерии."},
            ],
        }

        async def _run():
            await orchestrator.process("user-1", body)
            assert docs.calls == 1
            assert searcher.calls == 1

        asyncio.run(_run())
