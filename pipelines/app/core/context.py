from __future__ import annotations

from app.services.rag.document_service import RetrievedChunk
from app.services.web.models import ScrapedPage, WebSearchResult


class Context:
    """Собирает RAG-контекст и встраивает его в system message."""

    def inject(
        self,
        messages: list[dict],
        *,
        memories: list[str] | None = None,
        doc_chunks: list[RetrievedChunk] | None = None,
        web_search_results: list[WebSearchResult | dict] | None = None,
        scraped_texts: list[ScrapedPage | dict] | None = None,
    ) -> list[dict]:
        sections: list[str] = []

        if memories:
            mem_block = "\n".join(f"- {m}" for m in memories)
            sections.append(f"[ПАМЯТЬ О ПОЛЬЗОВАТЕЛЕ]\n{mem_block}")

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

        if web_search_results:
            search_block = "\n\n".join(
                self._format_search_result(r)
                for r in web_search_results
            )
            sections.append(
                "[РЕЗУЛЬТАТЫ ПОИСКА В ИНТЕРНЕТЕ]\n"
                + search_block
                + "\n\nОпирайся на эти данные, если они релевантны запросу."
            )

        if scraped_texts:
            scrap_block = "\n\n".join(
                self._format_scraped_page(s)
                for s in scraped_texts
            )
            sections.append(
                "[СОДЕРЖИМОЕ ВЕБ-СТРАНИЦ ИЗ ССЫЛОК]\n"
                + scrap_block
                + "\n\nОтветь на вопрос пользователя, используя этот текст."
            )

        formatting_rule = (
            "[ПРАВИЛА ФОРМАТИРОВАНИЯ ОТВЕТА]\n"
            "1. ВСЕГДА используй Markdown для форматирования текста.\n"
            "2. Выделяй ключевые слова **жирным шрифтом**.\n"
            "3. Используй заголовки (#, ##) для структурирования длинных ответов.\n"
            "4. Любой программный код, команды консоли, JSON или SQL-запросы ОБЯЗАТЕЛЬНО оборачивай в тройные обратные кавычки с указанием языка программирования, например: ```python, ```json, ```sql, ```bash.\n"
            "5. Для перечислений используй нумерованные (1., 2.) или ненумерованные (-) списки.\n"
            "6. Если в ответе есть данные, старайся представлять их в виде Markdown-таблиц, если это уместно."
        )
        sections.append(formatting_rule)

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
    
    def _format_search_result(result: WebSearchResult | dict) -> str:
        if isinstance(result, WebSearchResult):
            return f"[{result.title}]: {result.body} (URL: {result.href})"

        return f"[{result.get('title', 'Источник')}]: {result.get('body', '')} (URL: {result.get('href', '')})"


    def _format_scraped_page(page: ScrapedPage | dict) -> str:
        if isinstance(page, ScrapedPage):
            return f"[Содержимое страницы {page.url}]:\n{page.text}"

        return f"[Содержимое страницы {page['url']}]:\n{page['text']}"



context = Context()
