---
title: Интеграция с OpenWebUI
date: 2026-04-11
tags: [integration, openwebui]
status: draft
---

Цель

Пошаговая инструкция по использованию OpenWebUI (или форка) как фронтенда и интеграции его с Orchestrator (pipelines), Model Gateway (MWS GPT) и памятью (Postgres+pgvector).

> [!info]
> Предпочтительный подход — оставить OpenWebUI как внешний frontend и интегрировать его через HTTP/WS-контракты с Orchestrator в вашем репо. Форк нужен только при изменениях в UI, которые нельзя сделать через плагины.

Точки расширения

- UI
  - Input modes: text / voice / file / image / link
  - Manual model selector (override) + selected-model indicator
  - Source-of-truth view (показывать, какие факты/источники использованы)
- Backend
  - Новый endpoint: POST /api/orchestrator
  - Proxy option: OpenWebUI backend может проксировать запросы, чтобы скрыть MWS ключи
- Functions / Plugins
  - Register tools (web-search, scraper, image-gen) в UI через functions/

Контракт Orchestrator (рекомендуемый)

- POST /api/orchestrator
  - payload: {
      user_id: string,
      session_id: string,
      input_type: enum(text|voice|image|file|link),
      content: object,
      manual_model?: string,
      metadata?: object
    }
  - response: {
      reply: string,
      blocks: [{type: string, data: object}],
      tool_calls: array,
      debug: { selected_model: string, reason: string }
    }

Интеграционные паттерны

- Direct frontend → Orchestrator (CORS + bearer auth) — быстро для dev/demo
- Backend proxy (recommended for demo/prod) — OpenWebUI backend forwards requests to Orchestrator and injects auth
- Event/WS for streaming — WebSocket/SSE for token streaming and long-running job updates

Отладка и demo

- Логировать решения роутера и использованные факты
- Для demo включить подробный debug mode и показать источник ответа и top-K facts

Связанные заметки

- [[02-Architecture/AI Workspace Architecture]]
- [[04-Implementation/Implementation Plan]]
- [[07-Testing-QA/Demo Checklist]]