from __future__ import annotations

from app.services.rag.document_service import RetrievedChunk
from app.services.web.models import ScrapedPage, WebSearchResult


class Context:
    """Собирает весь контекст и встраивает его в system message."""

    def inject(
        self,
        messages: list[dict],
        *,
        memories: list[str] | None = None,
        doc_chunks: list[RetrievedChunk] | None = None,
        web_search_results: list[WebSearchResult] | None = None,
        scraped_texts: list[ScrapedPage] | None = None,
    ) -> list[dict]:
        sections: list[str] = []

        # 1. Память пользователя
        if memories:
            mem_block = "\n".join(f"- {m}" for m in memories)
            sections.append(f"[ПАМЯТЬ О ПОЛЬЗОВАТЕЛЕ]\n{mem_block}")

        # 2. Документы из RAG
        if doc_chunks:
            chunks_block = "\n\n".join(
                f"[Фрагмент {i + 1} из '{c.filename}' (релевантность: {c.score:.2f})]:\n{c.text}"
                for i, c in enumerate(doc_chunks)
            )
            sections.append(
                "[ДОКУМЕНТЫ ПОЛЬЗОВАТЕЛЯ]\n"
                + chunks_block
                + "\n\nЕсли ответ содержится в документах — опирайся на них. "
                "Укажи, из какого файла взята информация."
            )

        # 3. Результаты поиска в интернете
        if web_search_results:
            search_block = "\n\n".join(
                self._format_search_result(r) for r in web_search_results
            )
            sections.append(
                "[РЕЗУЛЬТАТЫ ПОИСКА В ИНТЕРНЕТЕ]\n"
                "Система уже выполнила поиск в интернете. "
                "Используй эти данные для ответа — не говори что не можешь искать.\n\n"
                + search_block
                + "\n\nОтветь на основе этих данных. Укажи источники (URL)."
            )

        # 4. Спарсенные страницы
        if scraped_texts:
            scrap_block = "\n\n".join(
                self._format_scraped_page(s) for s in scraped_texts
            )
            sections.append(
                "[СОДЕРЖИМОЕ ВЕБ-СТРАНИЦ]\n"
                "Система уже загрузила содержимое страниц по указанным ссылкам. "
                "Используй этот текст для ответа — не говори что не можешь открывать ссылки.\n\n"
                + scrap_block
            )

        # 5. Правила форматирования
        sections.append(
            "[ПРАВИЛА ФОРМАТИРОВАНИЯ ОТВЕТА]\n"
            "1. ВСЕГДА используй Markdown для форматирования текста.\n"
            "2. Выделяй ключевые слова **жирным шрифтом**.\n"
            "3. Используй заголовки (#, ##) для структурирования длинных ответов.\n"
            "4. Любой программный код, команды консоли, JSON или SQL-запросы ОБЯЗАТЕЛЬНО "
            "оборачивай в тройные обратные кавычки с указанием языка, например: "
            "```python, ```json, ```sql, ```bash.\n"
            "5. Для перечислений используй нумерованные (1., 2.) или ненумерованные (-) списки.\n"
            "6. Если в ответе есть данные, представляй их в виде Markdown-таблиц, если уместно."
        )

        system_content = "\n\n".join(sections)
        messages = list(messages)

        if messages and messages[0].get("role") == "system":
            messages[0] = {
                **messages[0],
                "content": messages[0]["content"] + "\n\n" + system_content,
            }
        else:
            messages.insert(0, {"role": "system", "content": system_content})

        return messages

    @staticmethod
    def _format_search_result(result: WebSearchResult) -> str:
        return f"[{result.title}]: {result.body} (URL: {result.href})"

    @staticmethod
    def _format_scraped_page(page: ScrapedPage) -> str:
        return f"[Содержимое страницы {page.url}]:\n{page.text}"


context = Context()
RAGContext = Context