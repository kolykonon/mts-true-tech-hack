from __future__ import annotations

import asyncio
import logging

from duckduckgo_search import DDGS

from app.services.web.models import WebSearchResult


class WebSearcher:
    """Поиск в интернете через DuckDuckGo."""

    def __init__(self, default_max_results: int = 3) -> None:
        self.default_max_results = default_max_results
        self.logger = logging.getLogger(f"{__name__}.WebSearcher")

    async def search(self, query: str, max_results: int | None = None) -> list[WebSearchResult]:
        """Возвращает нормализованный список результатов поиска."""
        limit = max_results or self.default_max_results
        self.logger.info("Поиск в интернете по запросу: '%s' (лимит: %d)", query, limit)

        def _do_search() -> list[WebSearchResult]:
            with DDGS() as ddgs:
                raw_results = list(ddgs.text(query, max_results=limit))

            normalized: list[WebSearchResult] = []
            for item in raw_results:
                if not isinstance(item, dict):
                    continue
                title = str(item.get("title") or item.get("heading") or "Источник").strip()
                body = str(item.get("body") or item.get("snippet") or "").strip()
                href = str(item.get("href") or item.get("url") or "").strip()
                if not (title or body or href):
                    continue
                normalized.append(WebSearchResult(title=title, body=body, href=href))
            return normalized

        try:
            results = await asyncio.to_thread(_do_search)
        except Exception as exc:
            self.logger.error("Ошибка поиска для '%s': %s", query, exc, exc_info=True)
            raise RuntimeError(f"web search failed for query: {query}") from exc

        self.logger.info("Найдено %d результатов для '%s'", len(results), query)
        return results
