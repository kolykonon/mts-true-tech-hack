---
title: "RAG: План тестирования и покрытие"
date: 2026-04-14
tags: [tests, rag, integration, embeddings]
status: draft
---

> [!info]
> Этот документ содержит риск-ориентированный план тестирования для RAG-подсистемы: эмбеддинги (single/batch), индексирование документов, векторное хранилище (Qdrant), репозитории БД и парсер файлов.  
> Сгенерирован в рамках ревью и стабилизации RAG.

См. также: [[10-Memory]] • [[RAG Architecture]] • [[pipelines/app/tests/test_rag.py]]

1) Область тестирования
- Эмбеддинги: single, batch, fallback (encoding_format), кеширование (Redis).
- Индексирование: chunking → embed_batch → upsert в Qdrant → запись метаданных в Postgres.
- Поиск / retrieval: ранжирование, threshold, совместимость Qdrant client API (.search vs .query_points).
- Парсер файлов: форматы, лимиты Excel, OOM-профили.
- Репозитории БД: фильтрация по user_id, права доступа.
- Обработка частичных ошибок: rollback/удаление точек и явные ошибки.

2) Краткий анализ рисков
> [!warning]
> Критические риски: потеря синхронизации Postgres ↔ Qdrant (частичные апдейты), неверные/неполные эмбеддинги (модель/контракт API), тесты которые мокают поведение прод‑сервисов и не ловят интеграционные регрессии.

3) Стратегия тестирования (приоритеты)
- Критические (автоматизировать в первую очередь):
  - end-to-end индексирование и retrieval с настоящими сервисами (Postgres, Qdrant, Redis, реальный MWS).  
  - эмбеддинги single + batch + fallback на 400.  
  - частичный fail path: если upsert в Qdrant частично упал — убедиться, что DocumentService откатывает/удаляет точки и возвращает явную ошибку.
- Важные:
  - кеширование и cache-hit/miss сценарии для embed_batch.
  - проверка репозиториев на user_id-поле (IDOR).
- Низкий приоритет:
  - нагрузочные тесты/производительность chunking на очень больших файлах (по необходимости).

4) Тест-кейсы (выборка, в формате pytest-ready)

- ID: RAG-EMB-01
  Title: Live single embedding (MWS)
  Preconditions: RUN_MWS_LIVE_TESTS=1 in-container, MWS_API_KEY set
  Steps:
    1. Call EmbeddingService.embed("тестовый текст")
  Expected result: returns non-empty vector of floats; length matches model dim
  Priority: Critical

- ID: RAG-EMB-02
  Title: Live batch embedding (MWS)
  Preconditions: same as above
  Steps:
    1. Call EmbeddingService.embed_batch([t1, t2])
  Expected result: returns list of 2 vectors; dims equal single embed; no ordering regression
  Priority: Critical

- ID: RAG-EMB-03
  Title: Batch embedding fallback on 400 (encoding_format)
  Preconditions: Simulate provider returning 400 for batch payload
  Steps:
    1. Mock MWS to return 400 with encoding_format error
    2. Call embed_batch -> expect retry with encoding_format and success
  Expected result: embed_batch succeeds via fallback; logged original error
  Priority: Critical

- ID: RAG-EMB-04
  Title: Embed_batch uses cache (Redis) to skip known texts
  Preconditions: Redis available
  Steps:
    1. Pre-seed cache for text A
    2. Call embed_batch([A, B])
  Expected result: only B sent to MWS; final result contains embeddings for A from cache
  Priority: Major

- ID: RAG-IDX-01
  Title: End-to-end indexing happy path
  Preconditions: Postgres, Qdrant, Redis, MWS live or recorded fixture
  Steps:
    1. Create test document owner=U
    2. Call DocumentService.index_document(document_id)
    3. Verify chunks saved in Postgres, vectors upserted to Qdrant, and metadata mapping
  Expected result: all chunks present in Qdrant; Postgres and Qdrant consistent
  Priority: Critical

- ID: RAG-IDX-02
  Title: Partial Qdrant upsert failure triggers rollback and error
  Preconditions: Qdrant configured to fail for subset of points
  Steps:
    1. Trigger indexing; intercept Qdrant upsert to fail for some points
  Expected result: DocumentService deletes any partially-upserted points and raises RuntimeError; Postgres should not reference unindexed vectors
  Priority: Critical

- ID: RAG-RET-01
  Title: Retrieval returns relevant chunks above threshold
  Preconditions: Pre-indexed doc with known content
  Steps:
    1. Call retrieve_relevant_chunks with query similar to content
  Expected result: top results include correct document chunk; scores > configured threshold
  Priority: Major

- ID: RAG-PARSER-01
  Title: Reject unsupported file types
  Preconditions: upload file.with.unknown.ext
  Steps: parse with DocumentParser
  Expected result: parser raises/returns explicit unsupported type error
  Priority: Major

- ID: RAG-SEC-01
  Title: Repo prevents cross-user access
  Preconditions: Two users U1, U2 and documents belonging to U1
  Steps: attempt DocumentRepo.get_document(doc_id, user_id=U2)
  Expected result: None or PermissionError
  Priority: Critical

5) Технологические детали для реализации тестов
- Маркеры pytest:
  - @pytest.mark.live_mws для тестов, требующих внешний MWS
  - @pytest.mark.integration для E2E с real Postgres/Qdrant/Redis
- Как запускать live tests в контейнере:
  docker compose exec -T pipelines sh -c 'RUN_MWS_LIVE_TESTS=1 MWS_API_KEY="$MWS_API_KEY" poetry run pytest /app/app/tests/test_rag.py -q -k live_mws'

> [!warning]
> Переменные окружения должны быть экспортированы внутри контейнера (docker-compose env или sh -c 'VAR=.. command'). Проверить `docker compose exec -T pipelines env | grep RUN_MWS_LIVE_TESTS`.

6) Пробелы в покрытии и рекомендации
- Недостаточно: нагрузочные и стресс тесты для embed_batch (параллелизм) — важно для производительности.
- Не хватает: тестов, эмулирующих сетевые таймауты/ретраи при MWS и Qdrant.
- Рекомендуется автоматизировать критические E2E тесты в CI на staging окружении с живыми сервисами или их тест-копиями.

7) Автоматизация: что делать в первую очередь
- Авто (high): реализовать и включить в CI тесты RAG-EMB-01/02/03 и RAG-IDX-01/02 (или их mocked variants + one live smoke test).
- Авто (med): кеширование и security tests (RAG-EMB-04, RAG-SEC-01).

8) Оценка готовности к релизу
- С текущими исправлениями: модульные тесты зелёные, но оставшиеся интеграционные риски (MWS контракт, Qdrant partial failure) делают релиз «умеренно рискованным» — рекомендую завершить E2E live smoke тесты перед релизом.

---

Следующее: хотите, чтобы я сразу реализовал тесты для embed (single + batch + cache) и E2E индексирования (срез) в pipelines/app/tests/test_rag.py? Или сначала предпочитаете короткий smoke-скрипт для запуска live тестов в контейнере?
