---
title: "RAG: Полная справка по коду"
date: 2026-04-14
tags: [rag, reference, code]
status: draft
---

> [!info]
> Эта заметка — централизованная справочная документация по всем файлам RAG-подсистемы. Цель — дать разработчикам и операторам быстрое понимание ответственности каждого файла, ключевых функций, ожидаемого поведения и мест для отладки.

Содержание
- Обзор
- Файлы и их ответственность
- Подробное описание кода (фрагменты + объяснения)
- Точки риска и рекомендации по отладке
- Как запускать тесты

---

Обзор
- Поток: файл -> парсер -> чанки -> репозиторий (Postgres) -> эмбеддинги -> Qdrant -> retrieval.
- Ключевые директории: pipelines/app/services/rag, pipelines/app/services/embeddings, pipelines/app/services/vector, pipelines/app/services/db

Файлы (быстрый список)
- pipelines/app/services/rag/document_service.py — оркестрация индексирования и retrieval
- pipelines/app/services/rag/document_repo.py — DB-операции для документов и чанков
- pipelines/app/services/rag/chunker.py — TextChunker: логика разбивки
- pipelines/app/services/rag/parser.py — FileParser: извлечение текста из файлов
- pipelines/app/services/embeddings/embedding_service.py — кеш + embed + embed_batch
- pipelines/app/services/mws_client.py — HTTP клиент для MWS (single/batch embeds, chat, images, audio)
- pipelines/app/services/vector/qdrant_store.py — адаптер Qdrant
- pipelines/app/services/db/models.py — ORM-модели Document/DocumentChunk/MemoryFact
- pipelines/app/tests/test_rag.py — тесты покрытия RAG

---

Подробно по файлам

1) pipelines/app/services/rag/document_service.py
> [!info]
> Оркестратор индексирования (index_document) и retrieval (retrieve_relevant_chunks).

Ключевые моменты кода (с пояснениями):

- Создание документа в БД
```
doc = await self.repo.create_document(session, user_id=user_id, filename=filename, content_type=content_type, size_bytes=len(text.encode("utf-8")))
```
Пояснение: запись создаётся до чанкинга — нужен id для привязки чанков и точек.

- Чанкинг и ранний выход
```
chunks_text = self.chunker.split(text)
if not chunks_text:
    self.logger.warning("Document %s produced 0 chunks (empty text?)", filename)
    return doc.id
```
Если текст пустой — документ создаётся, но индексирование завершается.

- Векторизация и валидация
```
vectors = await self.embedder.embed_batch([chunk.text for chunk in db_chunks])
if not vectors or len(vectors) != len(db_chunks):
    raise RuntimeError(...)
```
Защитный код: гарантирует, что для каждого чанка есть вектор.

- Upsert и откат при частичном провале
```
failed_chunks = []
for db_chunk, vector in zip(db_chunks, vectors):
    try:
        await self.vectors.upsert_chunk(...)
    except Exception:
        failed_chunks.append(db_chunk.chunk_index)
if failed_chunks:
    await self.vectors.delete_document_chunks(document_id=str(doc.id))
    raise RuntimeError("Document indexing failed ...")
```
Решение: при частичном провале удаляем уже записанные точки и поднимаем ошибку — это предотвращает рассинхронизацию Postgres ↔ Qdrant.


2) pipelines/app/services/rag/document_repo.py
> [!info]
> CRUD-операции для документов и чанков. Важно: все запросы фильтруются по user_id.

Ключевые API:
- create_document(session, user_id, ...)
- add_chunks(session, document_id, user_id, texts)
- get_document(session, document_id, user_id)
- list_user_documents(session, user_id)
- soft_delete_document(session, document_id, user_id)
- get_chunks_by_ids(session, ids, user_id)

Пояснение: репозиторий возвращает объекты SQLAlchemy; методы используют flush() после insert, чтобы получить id; фильтрация по user_id предотвращает IDOR.


3) pipelines/app/services/rag/chunker.py
> [!info]
> Текстовый чанкер: разбивает на предложения/строки, сохраняет таблицы в виде блоков, добавляет overlap.

Ключевые фрагменты:
- split(text): разбивает по параграфам, далее по предложениям; таблицы помечаются и каждая строка таблицы становится unit.
- _group_with_overlap(units): собирает чанки по max_sentences с overlap_before/after.
- _split_sentences: regex-логика с защитой аббревиатур.

Рекомендации: держать max_sentences таким, чтобы результирующий контекст укладывался в эмбеддинг/LLM ограничения.


4) pipelines/app/services/rag/parser.py
> [!info]
> FileParser: извлекает текст из txt/md/pdf/docx/xlsx; защищён от OOM при больших Excel.

Ключевые фрагменты/поведение:
- parse(filename, content_type, data): dispatcher по расширению/ct
- _parse_text: пытается кодировки utf-8, utf-16, cp1251, latin-1
- _parse_pdf: использует PyPDF2, логирует ошибки по страницам
- _parse_docx: python-docx, конвертирует таблицы в строки через _table_to_text
- _parse_excel: openpyxl read_only, обрезает после MAX_EXCEL_ROWS и добавляет сообщение об обрезке

Риски: при отсутствии зависимостей (PyPDF2, openpyxl, python-docx) бросается RuntimeError с подсказкой установить пакет.


5) pipelines/app/services/embeddings/embedding_service.py
> [!info]
> Логика кеширования + batch-эмбеддингов с fallback.

Основные моменты:
- _key(text): sha256(text) + модель — ключ для Redis
- embed(text): проверка кеша -> запрос single -> запись в кеш
- embed_batch(texts): нормализация, параллельное чтение кеша, вызов get_embeddings для отсутствующих, fallback на get_embedding для каждого
- Валидации: пустые строки запрещены, проверяется совпадение количества векторов

Пояснение: кеш снижает количество запросов к провайдеру; embed_batch пытается уменьшить вызовы через батч, но безопасно падает к per-item.


6) pipelines/app/services/mws_client.py
> [!info]
> Клиент MWS (httpx.AsyncClient). Поддерживает chat, chat stream, get_embedding, get_embeddings, image gen, audio.

Ключевые наблюдения:
- Использует один AsyncClient в объекте (правильный lifecycle). Есть close()/aclose().
- get_embeddings: при 400-с ошибке и подсказке про encoding_format логирует тело и повторяет запрос с {"encoding_format": "text"}.
- Формат ответов нормализуется: ожидается data -> list(items) -> item["embedding"] или items с index для батча.

Отладка: при 400 смотреть response.text / response.json() — клиент логирует эти данные перед retry.


7) pipelines/app/services/vector/qdrant_store.py
> [!info]
> Адаптер для Qdrant, устойчивый к версиям клиента/сервера.

Ключевые моменты:
- ensure_collections создает коллекции с VectorParams и Distance.COSINE
- upsert_chunk использует PointStruct и кладёт payload с полями: user_id, document_id, filename, chunk_index, text, chunk_id
- _search_points: сначала пробует client.search(...), затем client.query_points(...), затем нормализует ответ (points / result / list)
- delete_document_chunks использует FilterSelector для удаления по document_id

Пояснение: код уменьшает риск из-за несовпадения API qdrant-client и возвращаемых структур.


8) pipelines/app/services/db/models.py
> [!info]
> ORM модели: MemoryFact, Document, DocumentChunk. Важный момент — использование DateTime(timezone=True) для совместимости с Mapped[datetime].

Ключевые поля:
- Document.id (UUID), user_id, filename, content_type, size_bytes, is_deleted, meta, created_at
- DocumentChunk.document_id FK -> documents.id, user_id, chunk_index, text, created_at


9) pipelines/app/tests/test_rag.py
> [!info]
> Тесты покрывают: chunker, parser, embed_batch (cache, batch, fallback), DocumentService (happy + partial failure rollback), QdrantStore fallback.

Запуск: внутри контейнера с доступным MWS_API_KEY (если хотите исполнить live-эмбеддинги):
```
docker compose exec -T pipelines sh -c "MWS_API_KEY=\"$MWS_API_KEY\" poetry run pytest /app/app/tests/test_rag.py -q"
```

---

Точки риска и рекомендации
> [!warning]
> Критические риски: рассинхронизация Postgres ↔ Qdrant при частичных upsert; изменение контрактов провайдера (MWS); утечка секретов при запуске live-тестов в CI.

Рекомендации:
- Обрабатывать RuntimeError из index_document на уровне API (503/422 + suggestion to retry)
- Оставить live-тесты опциональными (через флаг или защищённый CI job)
- Добавить более подробные логи в mws_client при ошибках (включая request payload hash/id)

---


> [!success]
> Создана база справки: obsidian-docs/11-RAG/RAG-Reference.md
