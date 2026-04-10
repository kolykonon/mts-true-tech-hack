---
title: Архитектура системы
tags: [architecture, tech]
status: draft
---

Цель заметки

Дать технический обзор компонентов, потоков данных и решений, необходимых для реализации мульти-модального ИИ-пространства на базе OpenWebUI.

Компоненты (высокоуровнево)

- Клиентская часть (web UI)
  - Чат-интерфейс на базе OpenWebUI
  - Поддержка голосового ввода, drag&drop файлов, генерации картинок
- Backend / Orchestrator
  - Router — определяет тип задачи и выбирает модель/инструмент
  - Session Manager — управление контекстом и памятью
  - Tool Worker pool — плагины/адаптеры (ASR, VLM, image-gen, web-scraper, file-analyzer)
- Model Gateway (MWS GPT)
  - Единственная точка вызова моделей и инструментов через MWS GPT API
- Storage
  - Short-term context (in-memory / Redis)
  - Long-term memory (Postgres / vector DB для фактов и embeddings)
  - Files storage (S3-compatible / локально для демо)
- Security & Auth
  - OAuth / SSO для пользователей, шифрование контекста, управление доступом

Потоки данных

1. Ввод пользователя (текст/голос/файл/ссылка)
2. Preprocessor: ASR (если голос), OCR/VLM preprocessing (если изображение), file-type detection
3. Router: задача классифицируется (text, image, audio, file, web)
4. Router выбирает модель/инструмент:
   - Выбор автоматический + опция ручного переключения
5. Выполнение через Model Gateway (MWS GPT)
6. Ответ возвращается в UI; Session Manager обновляет память

Решения по памяти

- Краткосрочная память: последние N сообщений в сессии (хранится в Redis)
- Долгосрочная память: извлечённые факты и вехи пользователя, индексы в векторной БД
- Retrieval-Augmented Generation: при сборе ответа — поиск по долгосрочной памяти

Интеграционные точки OpenWebUI

- UI: чат-компоненты, input hooks, attachments
- Backend: заменить/расширить плагины вызова моделей на MWS GPT
- Session persistence: подключить Session Manager к существующей логике сохранения чатов

Ключевые архитектурные решения и обоснования

- Отделение Router и Model Gateway для гибкости в добавлении инструментов
- Векторное хранилище для долговременной памяти и релевантного поиска
- Пул воркеров для затратных задач (image-gen, web-scraping)

Открытые вопросы

- Выбор конкретной векторной БД (Weaviate/FAISS/Chroma)
- Стратегия ротации и кэширования больших моделей
- Политика хранения PII в памяти

Ссылки

- [[OpenWebUI Integration]]
- [[Requirements]]
- [[Security and Privacy]]