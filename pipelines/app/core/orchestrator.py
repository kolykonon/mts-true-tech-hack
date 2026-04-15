# app/core/orchestrator.py
from __future__ import annotations

import logging
from typing import Callable
import re

from app.config import settings
from app.core.router import Router, TaskType
from app.core.context import Context
from app.services.rag.document_service import DocumentService, RetrievedChunk
from app.services.memory.memory_service import MemoryService
from app.services.cache.redis_cache import RedisCache
from app.services.web.scraper import WebScraper
from app.services.web.search import WebSearcher
from app.services.web.models import ScrapedPage, WebSearchResult

# --- Правила маршрутизации данных ---
_WEB_SEARCH_PATTERNS = [
    re.compile(r"\b(сегодня|сейчас|новости|курс|актуальн|последн|найди\s+в\s+интернете|поищи|кто\s+такой|что\s+такое)\b", re.IGNORECASE),
]
_EXPLICIT_RAG_PATTERNS = [
    re.compile(r"\bпосмотри\s+в\s+файле\b", re.IGNORECASE),
    re.compile(r"\bв\s+документе\b", re.IGNORECASE),
    re.compile(r"\bиз\s+загруженного\b", re.IGNORECASE),
    re.compile(r"@\w[\w.\-]+\.\w{2,4}\b"), 
]

def _needs_web_search(text: str) -> bool:
    return any(p.search(text) for p in _WEB_SEARCH_PATTERNS)

def _is_explicit_rag(text: str) -> bool:
    return any(p.search(text) for p in _EXPLICIT_RAG_PATTERNS)

# app/core/orchestrator.py

import re

# OpenWebUI оборачивает запрос пользователя в RAG-промпт.
# Реальный вопрос всегда в конце, после </context> или после последнего \n\n
_OPENWEBUI_RAG_WRAPPER_PATTERN = re.compile(
    r"### Task:.*?### Output:.*?(?:</context>|$)\s*",
    re.DOTALL,
)

def _extract_real_user_query(text: str) -> str:
    """
    Извлекает реальный вопрос пользователя из обёртки OpenWebUI RAG-промпта.
    
    OpenWebUI оборачивает запрос так:
    ### Task:\nRespond to the user query...\n<context>...</context>\n\nРЕАЛЬНЫЙ ВОПРОС
    
    Нам нужен только РЕАЛЬНЫЙ ВОПРОС.
    """
    # Если нет признаков обёртки — возвращаем как есть
    if "### Task:" not in text:
        return text.strip()

    # Ищем текст после закрывающего тега </context>
    context_end = text.rfind("</context>")
    if context_end != -1:
        real_query = text[context_end + len("</context>"):].strip()
        if real_query:
            return real_query

    # Fallback: берем последний абзац (после последнего \n\n)
    parts = text.strip().rsplit("\n\n", 1)
    if len(parts) == 2:
        return parts[-1].strip()

    return text.strip()

_SYSTEM_PROMPT_SIGNATURES = [
    "### Task:\nSuggest",           # <- более специфично
    "### Task:\nGenerate",
    "follow-up questions or prompts",
    '"follow_ups"',                  # <- JSON ключ из ответа
    "JSON format: { \"follow_ups\"",
    "<chat_history>",
    "Generate a concise, 3-5 word",  # <- генерация заголовка чата
    "Create a concise title",
]

# Минимальная длина внутреннего запроса OpenWebUI (они очень длинные)
_MIN_INTERNAL_REQUEST_LENGTH = 300

def _is_openwebui_internal_request(messages: list[dict]) -> bool:
    """
    Внутренние запросы OpenWebUI (follow-up questions, заголовки чата).
    Признаки: нет реального вопроса пользователя, только служебный промпт.
    """
    last_user_content = None
    for m in reversed(messages):
        if m.get("role") == "user":
            last_user_content = m.get("content", "")
            break

    if not isinstance(last_user_content, str):
        return False

    # Если это RAG-обёртка OpenWebUI — извлекаем реальный запрос
    # и проверяем что он не пустой
    if "### Task:" in last_user_content:
        real_query = _extract_real_user_query(last_user_content)
        # Если реальный запрос есть — это не внутренний запрос
        if real_query and real_query != last_user_content.strip():
            return False
        # Если реального запроса нет — это внутренний запрос (follow-up, заголовок)
        return True

    # Для коротких запросов без обёртки — проверяем маркеры
    _INTERNAL_MARKERS = [
        "follow-up questions or prompts",
        '"follow_ups"',
        'JSON format: { "follow_ups"',
        "Generate a concise, 3-5 word",
        "Create a concise title",
    ]
    is_long = len(last_user_content) > 300
    has_marker = any(sig in last_user_content for sig in _INTERNAL_MARKERS)
    return is_long and has_marker


class Orchestrator:
    """
    Оркестратор: управляет потоком данных между Router, БД, Web и Context.
    Не знает про HTTP (FastAPI), знает только про бизнес-логику.
    """

    def __init__(
        self,
        *,
        router: Router,
        context: Context,
        memory_service: MemoryService,
        doc_service: DocumentService,
        web_scraper: WebScraper,
        web_searcher: WebSearcher,
        db_session_factory: Callable,
        route_cache: RedisCache | None = None,
    ) -> None:
        self.router = router
        self.context = context
        self.memory_service = memory_service
        self.doc_service = doc_service
        self.scraper = web_scraper
        self.searcher = web_searcher
        self.db_session_factory = db_session_factory
        self.route_cache = route_cache
        self.logger = logging.getLogger(self.__class__.__name__)

    async def process(self, user_id: str, body: dict) -> dict:
        messages: list[dict] = body.get("messages", [])

        # ── Диагностика входящего запроса ────────────────────────────────
        self.logger.info("=== ORCHESTRATOR START ===")
        self.logger.info("user_id=%r", user_id)
        self.logger.info("model_in_body=%r", body.get("model"))
        self.logger.info("chat_id=%r session_id=%r", body.get("chat_id"), body.get("session_id"))
        self.logger.info("messages_count=%d", len(messages))

        # ── Служебные запросы ─────────────────────────────────────────────
        is_internal = _is_openwebui_internal_request(messages)
        self.logger.info("is_internal=%s", is_internal)
        if is_internal:
            self.logger.info("SKIP: internal request -> returning early")
            body["model"] = settings.MWS_SETTINGS.LLM_MODEL
            return body

        last_user_text = self._extract_last_user_text(messages)
        self.logger.info("raw_last_user_text=%r", 
            (messages[-1].get("content", "") if messages else "")[:80])
        self.logger.info("extracted_last_user_text=%r", last_user_text[:80])
        self.logger.info("last_user_text=%r", last_user_text[:120] if last_user_text else "EMPTY")

        # ── Кэш маршрута ─────────────────────────────────────────────────
        route_key = self._route_key(user_id=user_id, body=body)
        self.logger.info("route_key=%r", route_key)
        previous_task = await self._load_previous_task(route_key) if route_key else None
        self.logger.info("previous_task=%r", previous_task)

        # ── ШАГ 1: Маршрутизация ─────────────────────────────────────────
        decision = self.router.decide(body, previous_task=previous_task)
        body["model"] = decision.model
        body["_task"] = decision.task.value
        self.logger.info("decision: task=%s model=%s", decision.task, decision.model)

        if route_key:
            await self._store_route(route_key, decision.task)
            self.logger.info("route stored: key=%r task=%s", route_key, decision.task)

        # ── ШАГ 2: Сбор данных ───────────────────────────────────────────
        memories: list[str] = []
        doc_chunks: list[RetrievedChunk] = []
        web_results: list[WebSearchResult] | None = None
        scraped_data: list[ScrapedPage] | None = None

        task_in_scope = decision.task in (TaskType.TEXT, TaskType.MANUAL, TaskType.VISION)
        self.logger.info("task_in_scope=%s", task_in_scope)

        if task_in_scope:
            # 2.1 Память
            self.logger.info("STEP 2.1: memory retrieval...")
            try:
                async with self.db_session_factory() as session:
                    memories = await self.memory_service.retrieve_relevant_facts(
                        session, user_id=user_id, query=last_user_text,
                    )
                self.logger.info("Memory OK: %d facts", len(memories))
                for i, m in enumerate(memories):
                    self.logger.info("  memory[%d]: %r", i, m[:80])
            except Exception as e:
                self.logger.error("Memory FAILED: %s", e, exc_info=True)

            # 2.2 RAG
            run_rag = self._should_run_rag(last_user_text, body)
            self.logger.info("STEP 2.2: RAG check run_rag=%s", run_rag)
            if run_rag:
                try:
                    async with self.db_session_factory() as session:
                        threshold = 0.50 if _is_explicit_rag(last_user_text) else 0.65
                        doc_chunks = await self.doc_service.retrieve_relevant_chunks(
                            user_id=user_id,
                            query=last_user_text,
                            limit=3,
                            threshold=threshold,
                        )
                    self.logger.info("RAG OK: %d chunks (threshold=%.2f)", len(doc_chunks), threshold)
                    for i, c in enumerate(doc_chunks):
                        self.logger.info("  chunk[%d]: file=%r score=%.3f", i, c.filename, c.score)
                except Exception as e:
                    self.logger.error("RAG FAILED: %s", e, exc_info=True)
            else:
                self.logger.info("RAG SKIP: no explicit file/document intent")

            # 2.3 Веб-парсинг
            self.logger.info("STEP 2.3: URL extraction...")
            urls = self.scraper.extract_urls(last_user_text)
            self.logger.info("URLs found: %s", urls)
            if urls:
                scraped_data = []
                for url in urls[:2]:
                    self.logger.info("Scraping: %s", url)
                    try:
                        page = await self.scraper.scrape(url)
                        if page:
                            scraped_data.append(page)
                            self.logger.info("Scraped OK: %s (%d chars)", page.url, len(page.text))
                        else:
                            self.logger.warning("Scraped None for: %s", url)
                    except Exception as e:
                        self.logger.error("Scrape FAILED for %s: %s", url, e, exc_info=True)

            # 2.4 Веб-поиск
            self.logger.info("STEP 2.4: web search check...")
            triggers = _needs_web_search(last_user_text)
            need_search = triggers
            self.logger.info(
                "need_search=%s (triggers=%s)",
                need_search, triggers,
            )
            if need_search:
                self.logger.info("Running web search: %r", last_user_text[:80])
                try:
                    web_results = await self.searcher.search(last_user_text)
                    self.logger.info("Web search OK: %d results", len(web_results) if web_results else 0)
                    for i, r in enumerate(web_results or []):
                        self.logger.info("  result[%d]: title=%r href=%r", i, r.title[:50], r.href)
                except Exception as e:
                    self.logger.error("Web search FAILED: %s", e, exc_info=True)
                    web_results = None

            # 2.5 Сохранение факта пользователя в долговременную память
            if self._should_persist_memory(last_user_text):
                self.logger.info("STEP 2.5: persisting user memory...")
                try:
                    async with self.db_session_factory() as session:
                        await self.memory_service.save_fact(
                            session,
                            user_id=user_id,
                            text=last_user_text,
                            source="chat_user",
                            kind="fact",
                            metadata={"origin": "chat"},
                        )
                    self.logger.info("Memory persist OK")
                except Exception as e:
                    self.logger.error("Memory persist FAILED: %s", e, exc_info=True)

        # ── ШАГ 3: Инжект контекста ──────────────────────────────────────
        self.logger.info(
            "STEP 3: inject context memories=%d chunks=%d web=%s scraped=%s",
            len(memories),
            len(doc_chunks),
            len(web_results) if web_results else 0,
            len(scraped_data) if scraped_data else 0,
        )
        body["messages"] = self.context.inject(
            messages,
            memories=memories,
            doc_chunks=doc_chunks,
            web_search_results=web_results,
            scraped_texts=scraped_data,
        )

        self.logger.info("=== ORCHESTRATOR END ===")
        return body

    @staticmethod
    def _route_key(user_id: str, body: dict) -> str | None:
        chat_id = body.get("chat_id") or body.get("session_id")
        if not chat_id:
            messages = body.get("messages") or []
            for message in messages:
                message_id = message.get("id")
                if message_id:
                    chat_id = message_id
                    break
        if not chat_id:
            # Fallback, если OpenWebUI не передал ни chat_id, ни message.id.
            return f"route:{user_id}:last"
        return f"route:{user_id}:{chat_id}"

    @staticmethod
    def _should_persist_memory(text: str) -> bool:
        stripped = text.strip()
        if len(stripped) < 8:
            return False
        if len(stripped) > 800:
            return False
        return True

    @staticmethod
    def _should_run_rag(text: str, body: dict) -> bool:
        if _is_explicit_rag(text):
            return True

        # OpenWebUI иногда отправляет references/files в features.
        features = body.get("features")
        if isinstance(features, dict):
            files = features.get("files")
            references = features.get("references")
            if files or references:
                return True

        return False

    async def _load_previous_task(self, route_key: str) -> TaskType | None:
        if not self.route_cache:
            return None

        cached = await self.route_cache.get_json(route_key)
        if isinstance(cached, dict):
            task = cached.get("task")
        else:
            task = cached

        if not isinstance(task, str):
            return None

        try:
            return TaskType(task)
        except ValueError:
            return None

    async def _store_route(self, route_key: str, task: TaskType) -> None:
        if not self.route_cache:
            return

        await self.route_cache.set_json(
            route_key,
            {"task": task.value},
            ttl_seconds=24 * 60 * 60,
        )

    @staticmethod
    def _extract_last_user_text(messages: list[dict]) -> str:
        for m in reversed(messages):
            if m.get("role") == "user":
                c = m.get("content", "")
                if isinstance(c, str):
                    return _extract_real_user_query(c)  # <- вызов должен быть здесь
                if isinstance(c, list):
                    text = " ".join(
                        p.get("text", "") for p in c
                        if isinstance(p, dict) and p.get("type") == "text"
                    )
                    return _extract_real_user_query(text)  # <- и здесь
        return ""
