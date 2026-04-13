from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Literal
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

    def __init__(self) -> None:
        self._re_image_gen = [re.compile(p, re.IGNORECASE) for p in _IMAGE_GEN_PATTERNS]
        self._re_image_edit = [re.compile(p, re.IGNORECASE) for p in _IMAGE_EDIT_PATTERNS]

    def _last_user_message(self, messages: list[dict[str, Any]]) -> dict[str, Any] | None:
        for m in reversed(messages):
            if m.get("role") == "user":
                return m
        return None

    def _extract_text(self, user_msg: dict[str, Any]) -> str:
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

    def _has_image_url(self, user_msg: dict[str, Any]) -> bool:
        c = user_msg.get("content")
        if not isinstance(c, list):
            return False
        return any(isinstance(p, dict) and p.get("type") == "image_url" for p in c)

    def _match_any(self, text: str, patterns: list[re.Pattern[str]]) -> bool:
        return any(p.search(text) for p in patterns)

    def decide(self, body: dict[str, Any]) -> RouteDecision:
        requested_model = body.get("model") or "router"
        messages: list[dict[str, Any]] = body.get("messages") or []

        if requested_model != "router":
            return RouteDecision(
                task=TaskType.MANUAL,
                model=str(requested_model),
            )

        user_msg = self._last_user_message(messages) or {}
        text = self._extract_text(user_msg)
        has_img = self._has_image_url(user_msg)

        if has_img and self._match_any(text, self._re_image_edit):
            return RouteDecision(
                task=TaskType.IMAGE_EDIT,
                model=settings.MWS_SETTINGS.IMAGE_GEN_MODEL,
            )

        if has_img:
            return RouteDecision(
                task=TaskType.VISION,
                model=settings.MWS_SETTINGS.VLM_MODEL,
            )

        if text and self._match_any(text, self._re_image_gen):
            return RouteDecision(
                task=TaskType.IMAGE_GEN,
                model=settings.MWS_SETTINGS.IMAGE_GEN_MODEL,
            )

        return RouteDecision(
            task=TaskType.TEXT,
            model=settings.MWS_SETTINGS.LLM_MODEL,
        )