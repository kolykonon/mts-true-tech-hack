---
title: Тестирование и QA
tags: [testing, qa]
status: draft
---

Стратегия тестирования

- Unit tests: backend router, adapters, session manager
- Integration tests: end-to-end flows (текст->LLM, голос->ASR->LLM, файл->analyzer)
- E2E: запуск OpenWebUI dev + orchestrator + fake MWS GPT (sandbox)
- Manual QA: сценарии из [[Demo Checklist]]

Test data

- Набор тестовых сообщений (текст), аудио, PDF и изображений
- Заглушки (mocks) для MWS GPT во время CI

Acceptance tests (smoke)

- Отправить голос и получить связный ответ
- Загрузить PDF и получить релевантный ответ
- Сгенерировать изображение по текстовому запросу

CI recommendations

- Запуск unit/integration с использованием mock-адаптера для MWS
- E2E в отдельном pipeline с docker-compose (опционально)

Баг-трек

- Категоризировать баги: функционал / UX / безопасность / производительность
- Перед релизом убедиться, что критические баги закрыты

Связанные заметки

- [[Implementation Plan]]
- [[Demo Checklist]]
