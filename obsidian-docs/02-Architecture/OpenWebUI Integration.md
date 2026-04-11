---
title: Интеграция с OpenWebUI
tags: [integration, openwebui]
status: draft
---

Цель

Подробно описать, как использовать OpenWebUI (или его форк) как базу интерфейса и как интегрировать наш роутер, Model Gateway (MWS GPT), memory и дополнительные инструменты.

1) Структура форка OpenWebUI

- UI-папка: компоненты чата, панели, attachment handlers
- Backend: API-эндпоинты для отправки/получения сообщений
- Плагины: места для подключения новых инструментов и моделей

2) Точки расширения и патчи

- UI hooks
  - Добавить input-панель с режимами: текст/голос/файл/картинка
  - Компонент ручного выбора модели (select)
  - Индикатор автоматического выбора модели
- Backend hooks
  - Перехват исходящих сообщений -> Preprocessing -> Router
  - Новый endpoint /api/orchestrator -> принимает обогащённые запросы и управляет execution flow
- Persistence
  - Использовать существующие механизмы сохранения чата, расширив модель данных для хранения memory-фактов и metadata

3) Как работает Orchestrator внутри OpenWebUI

- Вход: raw input + user metadata
- Preprocessors вызываются по типу входа
- Router -> решает модель/инструмент и собирает контекст
- Model Gateway (MWS GPT) вызывается с цепочкой инструкций и tool-calls
- Результат обрабатывается и возвращается в UI

4) Пошаговая интеграция (микро-итерации)

A. Подготовка
- Форкнуть OpenWebUI
- Убедиться, что локальная dev-версии работает

B. Добавить Orchestrator сервис
- Создать новый Python/Node сервис в репо или как модуль backend
- Экспортировать endpoint /api/orchestrator

C. UI изменения
- Добавить кнопки/режимы ввода
- Добавить feed для отображения tool-calls и источников ответа

D. Подключение MWS GPT
- Создать адаптер для вызовов MWS GPT (с поддержкой tool-calls)
- Конфиг: API key через env vars

E. Память и хранение
- Подключить Redis + векторную БД
- Миграция схемы чата (метаданные, ссылки на facts)

5) Примеры вызовов и контрактов

- /api/orchestrator POST
  - payload: { user_id, input_type, content, session_id, manual_model (opt) }
  - response: { reply, tool_calls:[], debug: { selected_model, reasoning }}

6) Советы по отладке

- Логирование router decisions
- Включить детальный debug output для demo
- Фичи флага (feature flags) для переключения автоматики

7) Рекомендации по демонстрации

- Подготовить demo-данные: 1) голосовой вопрос 2) файл PDF 3) изображение 4) web-link
- Включить видимость source-of-truth (откуда пришёл ответ)

Связанные заметки

- [[Architecture]]
- [[Implementation Plan]]
