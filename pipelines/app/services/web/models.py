from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WebSearchResult:
    title: str
    body: str
    href: str


@dataclass(frozen=True, slots=True)
class ScrapedPage:
    url: str
    text: str
