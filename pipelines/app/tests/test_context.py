from __future__ import annotations

from app.core.context import RAGContext
from app.services.web.models import ScrapedPage, WebSearchResult


class TestContext:
    def test_inject_formats_web_sources(self):
        context = RAGContext()

        result = context.inject(
            [{"role": "user", "content": "Привет"}],
            memories=["remembered"],
            web_search_results=[WebSearchResult(title="Title", body="Body", href="https://x.test")],
            scraped_texts=[ScrapedPage(url="https://y.test", text="Hello")],
        )

        assert result[0]["role"] == "system"
        assert "ПАМЯТЬ О ПОЛЬЗОВАТЕЛЕ" in result[0]["content"]
        assert "РЕЗУЛЬТАТЫ ПОИСКА В ИНТЕРНЕТЕ" in result[0]["content"]
        assert "СОДЕРЖИМОЕ ВЕБ-СТРАНИЦ ИЗ ССЫЛОК" in result[0]["content"]
