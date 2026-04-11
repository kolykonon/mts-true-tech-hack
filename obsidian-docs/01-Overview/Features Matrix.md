---
title: Матрица фич — обязательные и дополнительные
date: 2026-04-11
tags: [features, matrix]
status: draft
---

> [!info]
> Матрица используется для подготовки демонстрации и отображения статуса каждой фичи.

Обязательные (MVP)

- Мульти-модальность (текст, голос, изображение, файлы, ссылки) — status: not-started/partial
- Автоматический роутинг/выбор модели (router) — status: partial
- Ручной выбор модели (UI selector + override) — status: partial
- Short-term memory (Redis) — status: partial
- Long-term memory (Postgres + pgvector) — status: partial
- Вызовы моделей через MWS GPT (adapter) — status: partial
- Интеграция с OpenWebUI (frontend hooks) — status: partial

Бонусные (stretch)

- Image-generation pipeline (worker + UI) — status: planned
- Web-scraper / deep-read tool-call — status: planned
- Deep-research multi-step pipeline (aggregation + report) — status: planned
- Multi-turn memory editing UI — status: planned

Demo readiness checklist (как помечать)

- demo-ready — end-to-end протестировано локально
- partially-implemented — часть пути автоматизирована, нужен ручной шаг
- not-started — задача не начата

Критерии оценки фичи

- End-to-end работоспособность
- Интеграция в единый UX (не отдельные экраны)
- Надёжность и полезность долговременной памяти

Связанные заметки

- [[04-Implementation/Implementation Plan]]
- [[07-Testing-QA/Demo Checklist]]
