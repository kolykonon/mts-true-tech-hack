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
            search_items: list[str] = []
            for r in web_search_results:
                try:
                    search_items.append(self._format_search_result(r))
                except Exception:
                    # Fallback for dict-like or unexpected inputs
                    if isinstance(r, dict):
                        title = r.get("title", "result")
                        body = r.get("body", "")
                        href = r.get("href", "")
                    else:
                        title = getattr(r, "title", "result")
                        body = getattr(r, "body", str(r))
                        href = getattr(r, "href", "")
                    search_items.append(f"[{title}]: {body} (URL: {href})")
            search_block = "\n\n".join(search_items)
            sections.append(
                "[РЕЗУЛЬТАТЫ ПОИСКА В ИНТЕРНЕТЕ]\n"
                "Система уже выполнила поиск. Используй эти данные.\n\n"
                + search_block
            )

        if scraped_texts:
            scrap_items: list[str] = []
            for s in scraped_texts:
                try:
                    scrap_items.append(self._format_scraped_page(s))
                except Exception:
                    # Fallback for dict/str inputs
                    if isinstance(s, dict):
                        url = s.get("url", "<unknown>")
                        text = s.get("text", "")
                    else:
                        url = getattr(s, "url", "<unknown>") if hasattr(s, "url") else "<unknown>"
                        text = getattr(s, "text", str(s)) if hasattr(s, "text") else str(s)
                    scrap_items.append(f"[Содержимое страницы {url}]:\n{text}")
            scrap_block = "\n\n".join(scrap_items)
            sections.append(
                "[СОДЕРЖИМОЕ ВЕБ-СТРАНИЦ]\n"
                "Система загрузила страницы. Используй этот текст.\n\n"
                + scrap_block
            )

        formatting_rule = (
            "[ПРАВИЛА ФОРМАТИРОВАНИЯ]\n"
            "Отвечай в Markdown. Код — в тройных бэктиках с языком."
        )
        sections.append(formatting_rule)

        if not sections:
            return messages

        context_block = "\n\n".join(sections)
        messages = list(messages)

        # Находим последнее user-сообщение
        for i in range(len(messages) - 1, -1, -1):
            if messages[i].get("role") == "user":
                content = messages[i].get("content", "")

                if isinstance(content, str):
                    # Добавляем контекст ПЕРЕД вопросом пользователя
                    # чтобы он был виден в финальном промпте
                    messages[i] = {
                        **messages[i],
                        "content": f"{context_block}\n\n---\n\n{content}",
                    }
                elif isinstance(content, list):
                    # Для мультимодальных сообщений добавляем как text-парт
                    messages[i] = {
                        **messages[i],
                        "content": [
                            {"type": "text", "text": f"{context_block}\n\n---\n\n"},
                            *content,
                        ],
                    }
                break

        return messages

    @staticmethod
    def _format_search_result(result: WebSearchResult) -> str:
        return f"[{result.title}]: {result.body} (URL: {result.href})"

    @staticmethod
    def _format_scraped_page(page: ScrapedPage) -> str:
        return f"[Содержимое страницы {page.url}]:\n{page.text}"

context = Context()
RAGContext = Context