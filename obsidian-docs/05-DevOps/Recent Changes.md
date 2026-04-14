---
title: Последние изменения — Память и Инфраструктура
date: 2026-04-14
tags: [devops, memory, infra, tests]
status: draft
---

> [!info]
> Эта заметка фиксирует последние изменения кода и инфраструктуры, сделанные для стабилизации подсистемы памяти: Postgres, Redis, Qdrant и сопутствующий код в `pipelines/app`.
>
> См. также: [[10-Memory/Memory Services]], [[05-DevOps/CI_CD_Deployment_Runbook]], [[05-DevOps/Deployment and Runbook]].

Краткое содержание изменений

- Исправлены runtime-баги в codebase (см. список файлов ниже).
- Обновлён локальный docker-compose: добавлены/настроены redis и qdrant, выставлены переменные окружения для pipelines.
- Добавлен интеграционный smoke тест и pytest-обвязка для запуска внутри контейнера pipelines.
- Исправлены несовпадения типов и DSN-конфигурации (pg_url, redis_url) в `app/config.py`.
- MWS HTTP-клиент теперь правильно управляет lifecycle (единый AsyncClient + close()).

> [!warning]
> Перед любым апгрейдом Qdrant обязательно делайте бэкап каталога ./data/qdrant. Инструкции по апгрейду — в разделе "Qdrant: апгрейд и откат".

Что было изменено (файлы и краткое описание)

- pipelines/app/main.py
  - Исправлен импорт: использовался `from services...`, заменён на `from app.services...` чтобы работать при запуске как пакет.

- pipelines/app/config.py
  - REDIS_USER/REDIS_PASSWORD сделаны Optional (str | None).
  - Добавлены свойства `pg_url` и `redis_url`, строящие корректные DSN (`postgresql+asyncpg://`, `redis://`) с quote_plus для паролей.

- pipelines/app/services/mws_client.py
  - Убран `async with self.client` внутри методов; теперь используется единый `httpx.AsyncClient` в self.client и добавлен `close()`.
  - Рекомендация: зарегистрировать mws_client.close() в shutdown FastAPI.

- pipelines/app/services/db/models.py
  - Исправлены аннотации created_at/updated_at: использован `DateTime(timezone=True)` и annotation `datetime`.

- pipelines/app/services/vector/qdrant_store.py
  - Адаптер к Qdrant (AsyncQdrantClient). Upsert/ensure_collection реализованы.
  - Примечание: в тестах использована HTTP scroll endpoint как fallback для поиска (из-за различий версий клиента/сервера).

- pipelines/app/tests/
  - Добавлен integration_test.py (скрипт) и pytest-совместный test_integration_pytest.py
  - Добавлен conftest.py, обеспечивающий корректный sys.path при запуске pytest внутри контейнера.

- docker-compose.yaml
  - Добавлены/настроены сервисы redis и qdrant.
  - pipelines получает env: POSTGRES_*, REDIS_*, QDRANT_*.
  - Postgres init SQL монтируется в /docker-entrypoint-initdb.d (обратите внимание: выполняется только при первом инициализации volume).

- .env.example
  - Приведены в порядок переменные: POSTGRES_*, DATABASE_URL (asyncpg scheme), REDIS_URL, QDRANT_URL, MWS_API_KEY.

Интеграционный smoke тест — как запускать

> [!info]
> Тест находится: `pipelines/app/tests/test_integration_pytest.py`. Он выполняет end-to-end save_fact → Postgres → Qdrant → Redis checks, используя DummyEmbedder (фиксированный вектор).

Локальный запуск (в контейнере):

- Поднять стек:
  - docker compose up -d --build
- Запустить тесты через poetry в контейнере pipelines:
  - docker compose exec -T pipelines poetry run pytest /app/app/tests/test_integration_pytest.py -q

Альтернативный (скрипт):
  - docker compose exec -T pipelines python /app/app/tests/integration_test.py

Qdrant: апгрейд и откат

> [!warning]
> Апгрейд Qdrant может изменить формат on-disk данных. Обязательно поймайте и сохраните бэкап перед апгрейдом.

Шаги апгрейда (рекомендуется в staging/локально сначала):

1. Бэкап данных (на хосте):
   - tar -czf ./data/qdrant-backup-$(date +%s).tar.gz ./data/qdrant
2. Прочитать release notes между текущей и целевой версиями.
3. Поменять tag в docker-compose.yaml:
   - image: qdrant/qdrant:v1.17.1
4. docker compose pull qdrant
5. docker compose up -d --no-deps --force-recreate qdrant
6. Проверить логи и API:
   - docker compose logs -f qdrant
   - curl http://localhost:6333/collections
   - curl http://localhost:6333/health
7. Если откат нужен:
   - docker compose stop qdrant
   - rm -rf ./data/qdrant
   - tar -xzf ./data/qdrant-backup-<ts>.tar.gz -C ./data
   - вернуть старый тег и docker compose up -d --no-deps --force-recreate qdrant

Несовместимость client/server

> [!bug]
> В тестах появлялось предупреждение: qdrant-client 1.17.1 несовместим с сервером 1.13.4. Возможные решения:
> - Обновить сервер Qdrant до 1.17.x (см. выше).
> - Понизить зависимость клиента в pyproject: `poetry add qdrant-client==1.13.*`.
> - Использовать параметр `check_compatibility=False` при создании AsyncQdrantClient (временный обход).

Рекомендации и next steps

- Добавить `pytest`, `pytest-asyncio` и тестовые dev-зависимости в pyproject.toml (чтобы CI и локальные тесты были воспроизводимы).
- Включить интеграционный smoke test в CI как отдельный job, который поднимает ephemeral compose окружение и запускает тест.
- Зарегистрировать `mws_client.close()` в FastAPI shutdown handler.
- Решить стратегию: апгрейд Qdrant сервер или pin клиента — выбрать и зафиксировать в pyproject/docker-compose.
- Документировать процедуру сброса/очистки тестовых данных (Postgres/Qdrant) для повторяемых тестов.

> [!todo]
> - Прогнать smoke tests в CI (создать workflow). 
> - Зафиксировать qdrant-client/server policy (апгрейд vs pin).
> - Добавить cleanup/fixture для интеграционных тестов.

Связанные заметки

- [[10-Memory/Memory Services]] — подробная документация по коду памяти.
- [[05-DevOps/CI_CD_Deployment_Runbook]] — CI/CD и runbook обновления.
- [[05-DevOps/Deployment and Runbook]] — runbook по локальному развертыванию.

> [!success]
> Заметка создана — отредактируй по необходимости или раздели на дочерние заметки для CI/Backup/Testing инструкций.
