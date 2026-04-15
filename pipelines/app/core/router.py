from dataclasses import dataclass
from enum import Enum
import re
from typing import Any, AnyStr

from app.config import settings

_IMAGE_GEN_PATTERNS = [
    r"\bнарисуй\b",
    r"\bсгенерируй\s+(картинк|изображен|рисунк)\w*\b",
    r"\bсоздай\s+(картинк|изображен|рисунк)\w*\b",
    r"\bсделай\s+иллюстраци\w*\b",
    r"\bdraw\b",
    r"\bgenerate\s+image\b",
    r"\bcreate\s+image\b",
]

_IMAGE_EDIT_PATTERNS = [
    r"\bизмени\b",
    r"\bотредактируй\b",
    r"\bподправь\b",
    r"\bубери\b",
    r"\bудали\b",
    r"\bзамени\b",
    r"\bпоменяй\b",
    r"\bдобавь\b",
    r"\bсделай\s+фон\b",
    r"\bперекрась\b",
    r"\bсделай\s+в\s+стиле\b",
    r"\bсохрани\s+стиль\b",
    r"\bулучши\b",
    r"\bретуш\b",
]

class TaskType(str, Enum):
    MANUAL = "manual"
    TEXT = "text"
    VISION = "vision"
    IMAGE_GEN = "image_gen"
    IMAGE_EDIT = "image_edit"

@dataclass(frozen=True)
class RouteDecision:
    task: TaskType
    model: str



class Router:
    """Определяет тип задачи и выбирает (handler, model)."""

    @staticmethod
    def _get_messages(body: dict[str, Any]) -> list[dict[str, str]]:
        """Преобразует входящий запрос в формат сообщений для MWS GPT."""
        msgs = body.get("messages") or []
        return msgs

    @staticmethod
    def _last_user_message(messages: list[dict[str, Any]]) -> dict[str, Any] | None:
        for m in reversed(messages):
            if m.get("role") == "user":
                return m
        return None

    @staticmethod
    def _extract_text_from_user_message(user_msg: dict[str, Any]) -> str:
        """
        Для image_gen intent нам нужен текст.
        Для мультимодального content[] берём text-парт(ы).
        """
        c = user_msg.get("content")

        if isinstance(c, str):
            return c

        if isinstance(c, list):
            parts: list[str] = []
            for p in c:
                if not isinstance(p, dict):
                    continue
                if p.get("type") == "text" and isinstance(p.get("text"), str):
                    parts.append(p["text"])
                if p.get("type") == "text" and isinstance(p.get("content"), str):
                    parts.append(p["content"])
            return "\n".join(parts).strip()

        return ""

    def _has_image(self, messages: list[dict[str, Any]]) -> bool:
        for message in reversed(messages):
            content = message.get("content")
            if not isinstance(content, list):
                continue

            for prompt in content:
                if not isinstance(prompt, dict):
                    continue
                if prompt.get("type") == "image_url":
                    return True
        return False

    @staticmethod
    def _is_image_gen_intent(text: str) -> bool:
        t = text.lower()
        return any(re.search(p, t) for p in _IMAGE_GEN_PATTERNS)

    @staticmethod
    def _match_any(text: str, patterns: list[AnyStr]) -> bool:
        text = text.lower()
        for p in patterns:
            if re.search(p, text):
                return True
        return False

    @staticmethod
    def _should_reuse_previous_task(text: str, previous_task: TaskType | None) -> bool:
        if previous_task not in {TaskType.VISION, TaskType.IMAGE_GEN, TaskType.IMAGE_EDIT}:
            return False

        if len(text.strip()) <= 40:
            return True

        follow_up_markers = [
            r"\bещ[её]\b",
            r"\bещ[её]\s+раз\b",
            r"\bснова\b",
            r"\bпродолжи\b",
            r"\bпродолжай\b",
            r"\bтак\s+же\b",
            r"\bкак\s+раньше\b",
            r"\bтот\s+же\b",
            r"\bпоменяй\b",
            r"\bизмени\b",
            r"\bсделай\s+ещ[её]\b",
            r"\bagain\b",
            r"\bsame\b",
            r"\bcontinue\b",
        ]
        return any(re.search(pattern, text.lower()) for pattern in follow_up_markers)

    def decide(
        self,
        body: dict[str, Any],
        previous_task: TaskType | None = None,
    ) -> RouteDecision:
        requested_model = body.get("model") or "router"
        messages = self._get_messages(body)
        if requested_model != "router":
            return RouteDecision(task=TaskType.MANUAL, model=requested_model)

        user_msg = self._last_user_message(messages) or {}
        text = self._extract_text_from_user_message(user_msg)
        has_img = self._has_image(messages)

        if has_img and self._match_any(text, _IMAGE_EDIT_PATTERNS):
            return RouteDecision(task=TaskType.IMAGE_EDIT, model=settings.MWS_SETTINGS.IMAGE_GEN_MODEL)

        if has_img:
            return RouteDecision(task=TaskType.VISION, model=settings.MWS_SETTINGS.VLM_MODEL)

        if self._match_any(text, _IMAGE_GEN_PATTERNS):
            return RouteDecision(task=TaskType.IMAGE_GEN, model=settings.MWS_SETTINGS.IMAGE_GEN_MODEL)

        if self._should_reuse_previous_task(text, previous_task):
            if previous_task == TaskType.VISION:
                return RouteDecision(task=TaskType.VISION, model=settings.MWS_SETTINGS.VLM_MODEL)
            if previous_task in {TaskType.IMAGE_GEN, TaskType.IMAGE_EDIT}:
                return RouteDecision(task=previous_task, model=settings.MWS_SETTINGS.IMAGE_GEN_MODEL)

        return RouteDecision(task=TaskType.TEXT, model=settings.MWS_SETTINGS.LLM_MODEL)


router = Router()
