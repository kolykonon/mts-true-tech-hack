from typing import Any
import re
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
    r"\bизмени\b", r"\bотредактируй\b", r"\bподправь\b",
    r"\bубери\b", r"\bудали\b", r"\bзамени\b", r"\bпоменяй\b",
    r"\bдобавь\b", r"\bсделай\s+фон\b", r"\bперекрась\b",
    r"\bсделай\s+в\s+стиле\b", r"\bсохрани\s+стиль\b",
    r"\bулучши\b", r"\bретуш\b",
]

class Router:
    """Роутер. Автоматически распознает типы входящих запросов и направляет их в соответствующие модели"""

    def _get_messages(body: dict[str, Any]) -> list[dict[str, str]]:
        """Преобразует входящий запрос в формат сообщений для MWS GPT."""
        msgs = body.get("messages") or []
        return msgs
    
    def _last_user_message(self, messages: list[dict[str, Any]]) -> dict[str, Any] | None:
        for m in reversed(messages):
            if m.get("role") == "user":
                return m
        return None
    
    def _extract_text_from_user_message(self, user_msg: dict[str, Any]) -> str:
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

        c = user_msg.get("content")
        if not isinstance(c, list):
            return False

        for p in c:
            if not isinstance(p, dict):
                continue
            if p.get("type") == "image_url":
                return True
        return False

    def _is_image_gen_intent(self, text: str) -> bool:
        t = text.lower()
        return any(re.search(p, t) for p in _IMAGE_GEN_PATTERNS)
    
    def decide(self, body: dict[str, Any]) -> str:
        requested_model = body.get("model") or "router"
        messages = body.get("messages") or []

        if requested_model != "router":
            return requested_model
        
        user_msg = self._last_user_msg(messages) or {}
        text = self._extract_text(user_msg)
        has_img = self._has_image_url(user_msg)
        
        if self._has_img and self._match_any(text, _IMAGE_EDIT_PATTERNS):
            return settings.MWS_SETTINGS.MWS_SETTINGS.IMAGE_GEN_MODEL
        
        if self._has_img:
            return settings.MWS_SETTINGS.VLM_MODEL
        
        if self._match_any(text, _IMAGE_GEN_PATTERNS):
            return settings.MWS_SETTINGS.IMAGE_GEN_MODEL
        
        return settings.MWS_SETTINGS.LLM_MODEL