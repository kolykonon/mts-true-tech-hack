from __future__ import annotations

import io
import logging
from typing import ClassVar

logging.basicConfig(level=logging.INFO)


class FileParser:
    """
    Парсер файлов для RAG-системы. 
    Извлекает чистый текст из поддерживаемых форматов.
    """
    SUPPORTED_TYPES: ClassVar[set[str]] = {
        "text/plain",
        "text/markdown",
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/vnd.ms-excel",
    }
    MAX_EXCEL_ROWS: ClassVar[int] = 20_000

    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.FileParser")

    async def parse(self, filename: str, content_type: str, data: bytes) -> str:
        """
        Возвращает текст из файла.
        Для Excel возвращает структурированный текст (одна строка = одна строка таблицы).
        """
        fn = filename.lower()
        ct = content_type.lower()

        if fn.endswith((".txt", ".md")) or ct in ("text/plain", "text/markdown"):
            return self._parse_text(data)

        if fn.endswith(".pdf") or ct == "application/pdf":
            return self._parse_pdf(data)

        if fn.endswith(".docx") or ct == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
            return self._parse_docx(data)

        if fn.endswith((".xlsx", ".xls")) or ct in (
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/vnd.ms-excel",
        ):
            return self._parse_excel(data, filename)

        raise ValueError(f"Unsupported file type: content_type={content_type!r}, filename={filename!r}")

    def _parse_text(self, data: bytes) -> str:
        for enc in ("utf-8", "utf-16", "cp1251", "latin-1"):
            try:
                return data.decode(enc)
            except UnicodeDecodeError:
                continue
        return data.decode("utf-8", errors="replace")

    def _parse_pdf(self, data: bytes) -> str:
        try:
            import PyPDF2
        except ImportError:
            raise RuntimeError("PyPDF2 not installed: poetry add PyPDF2")

        reader = PyPDF2.PdfReader(io.BytesIO(data))
        pages: list[str] = []
        for i, page in enumerate(reader.pages):
            try:
                text = page.extract_text() or ""
                if text.strip():
                    pages.append(text)
            except Exception as e:
                self.logger.warning("Failed to extract pdf page %d: %s", i, e)
        return "\n\n".join(pages)

    def _parse_docx(self, data: bytes) -> str:
        try:
            import docx
            from docx.oxml.ns import qn
            from docx.text.paragraph import Paragraph
            from docx.table import Table
        except ImportError:
            raise RuntimeError("python-docx not installed: poetry add python-docx")

        doc = docx.Document(io.BytesIO(data))
        blocks: list[str] = []

        for block in doc.element.body:
            tag = block.tag.split("}")[-1] if "}" in block.tag else block.tag

            if tag == "p":
                para = Paragraph(block, doc)
                text = para.text.strip()
                if text:
                    blocks.append(text)

            elif tag == "tbl":
                table = Table(block, doc)
                blocks.append(self._table_to_text(
                    headers=[cell.text.strip() for cell in table.rows[0].cells] if table.rows else [],
                    rows=[
                        [cell.text.strip() for cell in row.cells]
                        for row in table.rows[1:]
                    ],
                    source="docx table",
                ))

        return "\n\n".join(blocks)

    def _parse_excel(self, data: bytes, filename: str) -> str:
        try:
            import openpyxl
        except ImportError:
            raise RuntimeError("openpyxl not installed: poetry add openpyxl")

        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        sheets: list[str] = []

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows_iter = ws.iter_rows(values_only=True)
            first_row = next(rows_iter, None)
            if first_row is None:
                continue

            headers = [str(c) if c is not None else "" for c in first_row]
            data_rows: list[list[str]] = []
            truncated = False
            for idx, row in enumerate(rows_iter, start=1):
                if idx > self.MAX_EXCEL_ROWS:
                    truncated = True
                    break
                data_rows.append([str(c) if c is not None else "" for c in row])

            sheet_text = self._table_to_text(
                headers=headers,
                rows=data_rows,
                source=f"лист '{sheet_name}' файла '{filename}'",
            )
            if truncated:
                sheet_text += (
                    f"\n(обрезано: достигнут лимит {self.MAX_EXCEL_ROWS} строк, "
                    "остальные строки не индексированы)"
                )
            sheets.append(sheet_text)

        wb.close()
        return "\n\n".join(sheets)

    @staticmethod
    def _table_to_text(headers: list[str], rows: list[list[str]], source: str) -> str:
        """
        Таблицу представляем как набор строк вида:
        "Заголовок1: значение1, Заголовок2: значение2, ..."
        """
        lines: list[str] = [f"[Таблица: {source}]"]

        if not rows:
            lines.append("(таблица пустая)")
            return "\n".join(lines)

        has_headers = any(h.strip() for h in headers)

        for row in rows:
            if not any(v.strip() for v in row):
                continue

            if has_headers:
                pairs = [
                    f"{h}: {v}"
                    for h, v in zip(headers, row)
                    if h.strip() or v.strip()
                ]
                lines.append(", ".join(pairs))
            else:
                lines.append(", ".join(v for v in row if v.strip()))

        return "\n".join(lines)
