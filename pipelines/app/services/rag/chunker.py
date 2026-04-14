from __future__ import annotations

import re


class TextChunker:
    """
    Нарезает текст на семантические чанки с перекрытием (overlap).
    Учитывает таблицы и абзацы.
    """

    def __init__(
        self,
        max_sentences: int = 5,
        overlap_sentences: int = 1,
    ) -> None:
        self.max_sentences = max_sentences
        self.overlap_sentences = overlap_sentences

    def split(self, text: str) -> list[str]:
        """
        Нарезает текст на чанки по предложениям/строкам (а не по символам).

        Логика:
        - Текстовые блоки (абзацы) → разбиваем на предложения → группируем по max_sentences
        - Блоки таблиц ([Таблица: ...]) → каждая строка = отдельная "единица"
        - Overlap: к каждому чанку добавляем 1 предложение до и 1 после
        """
        text = self._normalize(text)
        if not text:
            return []

        blocks = [b.strip() for b in re.split(r"\n{2,}", text) if b.strip()]

        all_units: list[tuple[str, bool]] = []

        for block in blocks:
            if block.startswith("[Таблица:"):
                table_lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
                header = table_lines[0] if table_lines else ""
                for line in table_lines[1:]:
                    unit_text = f"{header}\n{line}" if header else line
                    all_units.append((unit_text, True))
            else:
                sentences = self._split_sentences(block)
                for s in sentences:
                    all_units.append((s, False))

        if not all_units:
            return []

        return self._group_with_overlap(all_units)

    def _group_with_overlap(self, units: list[tuple[str, bool]]) -> list[str]:
        if not units:
            return []

        chunks: list[str] = []
        i = 0

        while i < len(units):
            body = units[i: i + self.max_sentences]
            overlap_before = units[max(0, i - self.overlap_sentences): i]
            overlap_after = units[i + self.max_sentences: i + self.max_sentences + self.overlap_sentences]

            all_parts = overlap_before + body + overlap_after
            chunk_text = self._join_units(all_parts)

            if chunk_text.strip():
                chunks.append(chunk_text.strip())

            i += self.max_sentences

        return chunks

    @staticmethod
    def _join_units(units: list[tuple[str, bool]]) -> str:
        if not units:
            return ""

        parts: list[str] = []
        for text, is_table in units:
            parts.append(text)

        has_tables = any(is_tbl for _, is_tbl in units)
        separator = "\n" if has_tables else " "
        return separator.join(p for p in parts if p.strip())

    @staticmethod
    def _normalize(text: str) -> str:
        text = re.sub(r"\r\n", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        text = re.sub(r"[ \t]{2,}", " ", text)
        return text.strip()

    def _split_sentences(self, text: str) -> list[str]:
        text = self._protect_abbreviations(text)
        raw = re.split(r"(?<=[.!?])\s+(?=[А-ЯЁA-Z\d\"])|(?<=\n)(?=[А-ЯЁA-Z\d])", text)

        sentences: list[str] = []
        for s in raw:
            s = self._restore_abbreviations(s).strip()
            if s:
                sentences.append(s)

        return sentences if sentences else [text.strip()]

    # --- защита сокращений ---

    _ABBREVIATIONS = [
        "т.д", "т.е", "т.к", "т.п", "т.н", "т.о",
        "и.о", "г.н", "проф", "руб", "коп", "млн", "млрд", "тыс",
        "ул", "пр-т", "пер", "г", "р",
        "ст", "п", "пп", "пп", "ч", "ч",
        "Mr", "Mrs", "Ms", "Dr", "Prof", "Fig", "etc", "vs",
    ]

    def _protect_abbreviations(self, text: str) -> str:
        for abbr in self._ABBREVIATIONS:
            placeholder = f"__ABBR_{abbr.replace('.', '_')}__"
            pattern = re.compile(r"\b" + re.escape(abbr) + r"\.", re.IGNORECASE)
            text = pattern.sub(placeholder, text)
        return text

    def _restore_abbreviations(self, text: str) -> str:
        for abbr in self._ABBREVIATIONS:
            placeholder = f"__ABBR_{abbr.replace('.', '_')}__"
            text = text.replace(placeholder, f"{abbr}.")
        return text