from __future__ import annotations

from app.services.rag.document_service import RetrievedChunk


def inject_rag_context(
    messages: list[dict],
    *,
    memories: list[str],
    doc_chunks: list[RetrievedChunk],
) -> list[dict]:
    """
    Добавляет память пользователя и релевантные чанки документов
    в system message (или создаёт новый).
    """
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

    if not sections:
        return messages

    system_content = "\n\n".join(sections)
    messages = list(messages)

    if messages and messages[0].get("role") == "system":
        messages[0] = {
            **messages[0],
            "content": messages[0]["content"] + "\n\n" + system_content,
        }
    else:
        messages.insert(0, {"role": "system", "content": system_content})

    return messages