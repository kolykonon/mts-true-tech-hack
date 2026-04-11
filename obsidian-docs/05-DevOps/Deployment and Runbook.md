---
title: Развёртывание и Runbook
tags: [deploy, runbook]
status: draft
---

Локальное развёртывание (для разработки)

- Требуется: Docker, Docker Compose, Node.js, Python3
- Запуск сервисов:
  - redis
  - postgres
  - модельный шлюз / or адаптер к MWS GPT (env: MWS_API_KEY)
  - OpenWebUI dev server

Пример (локально, docker-compose):
- redis:6379
- postgres:5432

Переменные окружения (минимум)

- MWS_API_KEY
- DATABASE_URL
- REDIS_URL
- STORAGE_PATH
- SECRET_KEY

Production notes

- Использовать managed Postgres и Redis
- Предусмотреть TLS для внешних соединений
- Хранить секреты в vault (HashiCorp/Cloud Secrets)
- Горизонтальное масштабирование worker pool по очереди задач

Runbook — частые ситуации

- Если Orchestrator не отвечает: проверить логи, перезапустить сервис, проверить подключение к MWS
- Если ответы от моделей некорректны: включить debug logging, воспроизвести запрос
- Если память возвращает неверный факт: проверить pipeline создания embeddings и поиск в векторной БД

Backups

- Регулярный бэкап Postgres
- Бэкап конфигураций и ключей

Связанные заметки

- [[Security and Privacy]]
- [[Implementation Plan]]
