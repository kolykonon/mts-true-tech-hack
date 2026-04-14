from __future__ import annotations

import asyncio
import logging
import re

import trafilatura

from app.services.web.models import ScrapedPage


class WebScraper:
    """Извлекает читабельный текст со страницы по URL."""

    def __init__(self, max_chars: int = 4000) -> None:
        self.max_chars = max_chars
        self.logger = logging.getLogger(f"{__name__}.WebScraper")
        self._url_regex = re.compile(r"(https?://[^\s<>'\"()\]]+|www\.[^\s<>'\"()\]]+)", re.IGNORECASE)
        self._markdown_link_regex = re.compile(r"\[[^\]]+\]\((https?://[^)\s]+)\)")

    def extract_urls(self, text: str) -> list[str]:
        """Извлекает URL из обычного текста и markdown-ссылок."""
        urls = [match.group(1) for match in self._markdown_link_regex.finditer(text)]
        urls.extend(match.group(1) for match in self._url_regex.finditer(text))

        normalized: list[str] = []
        seen: set[str] = set()
        for url in urls:
            url = url.rstrip(".,;:!?")
            if url.startswith("www."):
                url = f"https://{url}"
            if url in seen:
                continue
            seen.add(url)
            normalized.append(url)
        return normalized

    async def scrape(self, url: str) -> ScrapedPage | None:
        """
        Скачивает страницу и возвращает очищенный markdown.
        Возвращает None, если страницу не удалось получить или извлечь.
        """
        self.logger.info("Начинаю парсинг URL: %s", url)

        downloaded = await asyncio.to_thread(trafilatura.fetch_url, url)
        if not downloaded:
            self.logger.warning("Не удалось скачать страницу: %s", url)
            return None

        text = await asyncio.to_thread(
            trafilatura.extract,
            downloaded,
            include_comments=False,
            include_tables=True,
            output_format="markdown",
        )

        if not text:
            self.logger.warning("Не удалось извлечь текст из: %s", url)
            return None

        if len(text) > self.max_chars:
            text = text[: self.max_chars] + "\n\n[...Текст обрезан для экономии контекста...]"
            self.logger.info("Текст обрезан до %d символов для %s", self.max_chars, url)

        self.logger.info("Успешно спарсено %s", url)
        return ScrapedPage(url=url, text=text)
