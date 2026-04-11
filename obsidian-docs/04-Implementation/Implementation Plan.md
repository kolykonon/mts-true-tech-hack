---
title: План реализации
tags: [plan, roadmap]
status: draft
---

Краткое резюме

План разбит на итерации: MVP (демо-готовый), Stretch (доп. сценарии). Каждая задача — минимально автономный todo, который можно выполнять параллельно.

MVP (минимальный набор для показа)

1. Форк OpenWebUI и запуск dev-версии
2. Orchestrator service: endpoint /api/orchestrator
3. Router: простая классификация input (text/image/audio/file/web)
4. Adapter к MWS GPT для вызовов моделей
5. UI: режимы ввода (текст, голос, файл, ссылка) + отображение source
6. Память: короткосрочная (Redis) + простой long-term facts (Postgres)
7. Демонстрационный сценарий: голосовой вопрос -> файл -> изображение

Stretch (желательно для дополнительных баллов)

- Image-generation workflow (Stable Diffusion adapter)
- Advanced RAG with semantic search (vector DB)
- Web-scraper tool-call и parsing link content
- Multi-turn memory editing UI
- Role-based access and user profiles

Детализованные задачи (примерный breakdown)

- Infra
  - Задеплоить Redis и Postgres локально (Docker)
  - Настроить env и secrets
- Backend
  - Создать Orchestrator scaffold
  - Реализовать Router + unit tests
  - Adapter для MWS GPT
  - Session Manager
- Frontend
  - Вставить UI hooks в OpenWebUI
  - Реализовать voice input + ASR hook
  - Attachment handling и preview
- Integrations
  - Image-gen worker
  - Web-scraper worker
- QA & Demo
  - Написать набор тестовых сценариев
  - Подготовить demo data

Кто и что (роли)

- Product / Orchestration: бизнес-аналитика, дефиниция сценариев
- Backend: Orchestrator, Router, Adapter
- Frontend: изменение OpenWebUI, голосовой ввод
- AI/Models: конфигурация MWS GPT и tool-calls
- QA: сценарии и приемочные тесты

Acceptance criteria (MVP)

- Пользователь может отправить голос/текст/файл/ссылку и получить корректный ответ
- Router автоматически выбирает модель минимум в 80% тестовых сценариев
- Сессии сохраняют контекст между сообщениями
- Демонстрация включает 3 мульти-модальных сценария

Следующие шаги

- Разбить MVP на конкретные todos и начать параллельную реализацию
- Подготовить окружение для разработки (Docker compose)

Связанные заметки

- [[Project Overview]]
- [[OpenWebUI Integration]]
- [[Features Matrix]]
