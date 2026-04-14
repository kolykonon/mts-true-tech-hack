from __future__ import annotations

import asyncio
import os
from types import SimpleNamespace

os.environ.setdefault("POSTGRES_HOST", "localhost")
os.environ.setdefault("POSTGRES_PORT", "5432")
os.environ.setdefault("POSTGRES_USER", "postgres")
os.environ.setdefault("POSTGRES_PASSWORD", "postgres")
os.environ.setdefault("POSTGRES_DB", "postgres")
os.environ.setdefault("REDIS_HOST", "localhost")
os.environ.setdefault("REDIS_PORT", "6379")
os.environ.setdefault("REDIS_DB", "0")
os.environ.setdefault("QDRANT_URL", "http://localhost:6333")
os.environ.setdefault("QDRANT_PORT", "6333")

from app.core.context import RAGContext
from app.services.web.models import ScrapedPage, WebSearchResult
from app.services.web.scraper import WebScraper
from app.services.web.search import WebSearcher


class FakeDDGS:
    def __init__(self, results: list[dict]) -> None:
        self._results = results

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def text(self, query: str, max_results: int):
        return list(self._results)


class TestWebServices:
    def test_web_searcher_normalizes_results(self, monkeypatch):
        monkeypatch.setattr(
            "app.services.web.search.DDGS",
            lambda: FakeDDGS(
                [
                    {"title": "Alpha", "body": "Body A", "href": "https://a.test"},
                    {"heading": "Beta", "snippet": "Body B", "url": "https://b.test"},
                    "skip-me",
                ]
            ),
        )

        async def _run():
            results = await WebSearcher(default_max_results=5).search("query")
            assert results == [
                WebSearchResult(title="Alpha", body="Body A", href="https://a.test"),
                WebSearchResult(title="Beta", body="Body B", href="https://b.test"),
            ]

        asyncio.run(_run())

    def test_web_scraper_extracts_urls_and_truncates(self, monkeypatch):
        scraper = WebScraper(max_chars=20)
        urls = scraper.extract_urls("See [one](https://a.test) and https://b.test, plus www.c.test.")
        assert urls == ["https://a.test", "https://b.test", "https://www.c.test"]

        monkeypatch.setattr("app.services.web.scraper.trafilatura.fetch_url", lambda url: "downloaded")
        monkeypatch.setattr("app.services.web.scraper.trafilatura.extract", lambda *args, **kwargs: "x" * 50)

        async def _run():
            page = await scraper.scrape("https://example.test")
            assert page == ScrapedPage(
                url="https://example.test",
                text="x" * 20 + "\n\n[...Текст обрезан для экономии контекста...]",
            )

        asyncio.run(_run())

    def test_rag_context_accepts_web_dataclasses(self):
        context = RAGContext()
        messages = [{"role": "user", "content": "Привет"}]

        result = context.inject(
            messages,
            memories=["m1"],
            web_search_results=[WebSearchResult(title="Title", body="Snippet", href="https://x.test")],
            scraped_texts=[ScrapedPage(url="https://y.test", text="Hello")],
        )

        assert result[0]["role"] == "system"
        assert "РЕЗУЛЬТАТЫ ПОИСКА В ИНТЕРНЕТЕ" in result[0]["content"]
        assert "СОДЕРЖИМОЕ ВЕБ-СТРАНИЦ ИЗ ССЫЛОК" in result[0]["content"]
