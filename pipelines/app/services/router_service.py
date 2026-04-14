import re
from typing import Any, AnyStr

from app.core.config import settings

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


class Router:
    """Роутер. Автоматически распознает типы входящих запросов и направляет их в соответствующие модели"""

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
            parts = []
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
        user_msg = self._last_user_message(messages)
        if not user_msg:
            return False

        content = user_msg.get("content")
        if not isinstance(content, list):
            return False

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

    def decide(self, body: dict[str, Any]) -> str:
        requested_model = body.get("model") or "router"
        messages = self._get_messages(body)
        if requested_model != "router":
            return requested_model

        user_msg = self._last_user_message(messages) or {}
        text = self._extract_text_from_user_message(user_msg)
        has_img = self._has_image(messages)

        if has_img and self._match_any(text, _IMAGE_EDIT_PATTERNS):
            return settings.MWS_SETTINGS.IMAGE_GEN_MODEL

        if has_img:
            return settings.MWS_SETTINGS.VLM_MODEL

        if self._match_any(text, _IMAGE_GEN_PATTERNS):
            return settings.MWS_SETTINGS.IMAGE_GEN_MODEL

        return settings.MWS_SETTINGS.LLM_MODEL


router = Router()
