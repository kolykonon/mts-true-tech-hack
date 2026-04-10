---
title: Вклад в проект
tags: [contributing]
status: draft
---

Как начать

1. Форкнуть репозиторий
2. Установить зависимости (см. README проекта)
3. Запустить docker-compose (redis, postgres) для локальной разработки

Код стайл и тесты

- Backend: Python (black, pytest) или Node (eslint, jest)
- Frontend: следовать существующей кодовой базе OpenWebUI

Добавление новой модели/адаптера

- Создать новый модуль в adapters/
- Реализовать интерфейс: call_model(payload) -> standardized response
- Добавить unit-тесты и интеграционные тесты

PR process

- Открывать PR в ветку feature/*
- Нужны минимум 1 approval и green CI

Контакты

- Владелец проекта (указать в frontmatter при назначении)

---

Спасибо за вклад! Пожалуйста, оформляйте PRs небольшими и с хорошими описаниями.