---
title: AI Workspace — Архитектура
date: 2026-04-11
tags: [architecture, ai-workspace]
status: draft
---

> [!info]
> Центральная заметка с архитектурой "ai-workspace" — где размещать компоненты, их ответственность и как они взаимодействуют. Документация обновлена под использование Postgres + pgvector.

Краткая сводка

Проект спроектирован как монорепозиторий с отдельными сервисами: OpenWebUI (frontend), Orchestrator (pipelines FastAPI), воркеры-инструменты (image-gen, web-scraper) и хранилища (Postgres с pgvector, Redis, файловое хранилище). Основная интеграционная точка — HTTP/WS API Orchestrator: /api/orchestrator.

> [!warning]
> Секреты (MWS API ключи и т.п.) не должны находиться в репозитории. Используйте .env (в .gitignore) или секрет-менеджер для production.

Структура репозитория
```
aai-workspace/
│
├── docker-compose.yml
├── .env
├── .env.example
├── README.md
│
│
├── pipelines/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── poetry.lock
│   │
│   └── app/
│       ├── __init__.py
│       ├── main.py                   # FastAPI app + роутеры
│       ├── config.py                 # pydantic-settings
│       │
│       ├── api/                      # HTTP эндпоинты
│       │   ├── __init__.py
│       │   ├── chat.py               # POST /v1/chat/completions
│       │   ├── models.py             # GET  /v1/models
│       │   └── tool_server.py        # POST /tools/search
│       │                             # POST /tools/scrape
│       │
│       ├── core/                     # Бизнес-логика
│       │   ├── __init__.py
│       │   ├── router.py             # detect_task, pick_model
│       │   ├── memory.py             # load/inject/save memory
│       │   └── research.py           # deep research pipeline
│       │
│       └── services/                 # Адаптеры к внешним сервисам
│           ├── __init__.py
│           ├── mws_client.py         # MWS GPT API
│           ├── web_search.py         # DuckDuckGo
│           ├── scraper.py            # BeautifulSoup
│           ├── asr_client.py         # Whisper / ASR
│           └── db/
│               ├── __init__.py
│               ├── client.py         # Connection pool (postgres или qdrant)
│               ├── memory_repo.py    # Обычные данные (postgres)
│               └── vector_repo.py    # Векторный поиск 
│
│
├── infra/
│   └── sql/
│       └── init.sql
│
├── scripts/
│   └── seed_demo.py                  # Авто-регистрация Tool Server в OpenWebUI
│
├── data/                             
├── docs/
└── .gitignore
```

Компоненты и зоны ответственности

- OpenWebUI (frontend)
  - UI, manual model selector, attachment UI, display of sources and tool provenance
  - Отправляет запросы в Orchestrator; может проксировать через backend для сокрытия ключей

- Orchestrator (pipelines FastAPI)
  - Основная логика: preprocessing → routing → memory injection → call MWS/tools
  - Обрабатывает manual override (manual_model), trace/logging решений маршрутизации
  - Управляет очередями для длительных задач (enqueue на workers)

- Tools / Workers
  - ASR/VLM/image-gen/web-scraper реализуются как адаптеры; длительные операции выполняются воркерами (RQ/Celery)
  - Работники записывают результаты/артефакты в файловое хранилище и факты в Postgres

- Persistence
  - Redis — short-term session context, job queue
  - Postgres + pgvector — транзакционные данные и embeddings/semantic search
  - File storage (S3 or local mount) — медиа и артефакты

Postgres + pgvector — рекомендации (MVP-ready)

> [!info]
> Использование pgvector внутри Postgres даёт простую, транзакционно корректную платформу для RAG без отдельной vector DB.

- Пример таблиц:
  - users(id PK, display_name, email, created_at)
  - sessions(id PK, user_id FK, last_active, metadata JSONB)
  - messages(id PK, session_id FK, user_id FK, role, text, created_at)
  - facts(id PK, session_id FK, key, value, embedding VECTOR, created_at)

- Индексы:
  - CREATE INDEX ON facts USING ivfflat (embedding vector_column, params);
  - JSONB GIN indexes для metadata queries

- Embedding flow:
  - On fact creation: compute embedding (MWS or local encoder) → upsert into facts (embedding)
  - On query: nearest-neighbors search in pgvector → inject top-K facts into prompt

Поток данных (упрощённо)

1. OpenWebUI → POST /api/orchestrator {user_id, session_id, input_type, content}
2. Orchestrator: preprocess (ASR/OCR/type detect)
3. Router: decide model/tool (or apply manual override)
4. Memory: retrieve from Postgres/pgvector + short-term from Redis and inject into prompt
5. Orchestrator calls MWS/Tools
6. For long jobs: enqueue to worker; workers write artifacts to file storage and facts to Postgres
7. Response returns to UI; session/memory updated

Развёртывание и локальная разработка

> [!info]
> docker-compose поднимает orchestrator, redis, postgres(with pgvector). Для быстрого prototyping можно заменить pgvector на локальный vector-store, но для демо RAG — использовать pgvector.

- infra/sql/init.sql должен содержать: create extension if not exists vector (pgvector), create tables, and basic indexes
- Запуск: docker compose up --build

Tradeoffs и риски

- Быстрая итерация vs модульность: отдельный Orchestrator ускоряет разработку, но требует синхрона API с UI.
- Хранение больших файлов: использовать S3/монтируемые каталоги и никогда не хранить большие файлы в гите.
- MWS лимиты/латентность: предусмотреть очередь, retry и fallback-режимы.

> [!bug]
> Риск: прямой пуш большого форка OpenWebUI в существующий origin может вызвать ошибки (HTTP 413). Используйте submodule/subtree или отдельный форк.

Следующие шаги

- Записать infra/sql/init.sql с созданием extension pgvector и схемой таблиц
- Создать ветку feature/orchestrator и добавить skeleton pipelines
- Настроить docker-compose и локальный запуск
- Написать unit/integration tests для router, memory и vector_repo

Связанные заметки

- [[Project Overview]]
- [[Implementation Plan]]
- [[OpenWebUI Integration]]
- [[Deployment and Runbook]]
- [[Security and Privacy]]
- [[Features Matrix]]
- [[Demo Checklist]]
