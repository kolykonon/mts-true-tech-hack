---
title: CI/CD, Environments, and Runbook
date: 2026-04-14
tags: [devops, ci, deploy, runbook]
status: draft
---

> [!info]
> Эта заметка — операционный хаб для непрерывной доставки, локальной разработческой среды, наблюдаемости и runbook'ов для проекта. Связанные заметки: [[05-DevOps/Deployment and Runbook]], [[10-Memory/Memory Services]].

Context

- Коротко: цель — обеспечить воспроизводимую локальную среду, простую CI/CD трассу и минимальный production-safe развёртываемый путь с наблюдаемостью и откатом.
- Стадия продукта: ранний MVP — не требуется сложная k8s-инфраструктура; приоритет — простота, надёжность и быстрый feedback.

> [!warning]
> Предложенное — баланс между простым локальным разработчиком workflow и минимально безопасным production. Не использовать в проде без секрет-менеджера и TLS.

Recommended setup

- Local (developer): Docker Compose orchestrates services: pipelines (FastAPI), postgres, redis, qdrant, open-webui. Use .env for local secrets; include .env.example in repo.
- Staging: single-host Docker (Compose v2) or lightweight k8s (e.g., K3s) depending on team familiarity.
- Production: managed Postgres (RDS/Cloud SQL), managed Redis (Elasticache/MemoryDB) or Redis Cloud, Qdrant hosted service or self-hosted on dedicated VM/cluster; app in containers behind an ingress with TLS.

CI/CD flow (recommended GitHub Actions)

1. Pull request checks (fast feedback):
   - install dependencies (pip install -r requirements.txt)
   - run linters (flake8/isort/ruff)
   - run unit tests (pytest -q)
   - static security scan (bandit or snyk)
2. Merge to main (release pipeline):
   - build container image (docker build + tag)
   - run integration smoke (docker-compose --profile smoke test) — optional ephemeral services
   - push image to registry (GitHub Container Registry)
   - deploy to staging (SSH/Ansible, or GitHub deploy action to k8s)
3. Release to prod: manual approval step; deploy image to production infra; run post-deploy smoke tests.

Automation recommendations

- Keep artifacts immutable: tag images with commit SHA.
- Use environment-specific config only via env vars / secrets.
- Make CI idempotent and fast (<10 minutes ideally).

Environment strategy

- Local: .env (not committed) loaded by docker-compose. Provide .env.example with placeholders (already in repo).
- Staging/Prod: use GitHub Secrets, HashiCorp Vault or cloud secret manager. Never commit credentials.
- Env naming: keep consistent keys used in code (MWS_API_KEY, DATABASE_URL (postgresql+asyncpg://...), REDIS_URL (redis://...), QDRANT_URL).

> [!todo]
> - Verify all apps read the same config keys; align names in code and .env.example.

Observability and health

- Health endpoints:
  - pipelines: /health (return service, db, cache, qdrant statuses)
  - postgres: pg_isready
  - redis: PING
  - qdrant: /collections and /health

- Logging:
  - Structured JSON logs for services.
  - Forward logs to a central location in staging/prod (LogDNA/Datadog/CloudWatch).

- Metrics:
  - Expose Prometheus metrics endpoint on pipelines (latencies: embeddings, qdrant, postgres; cache hit/miss).
  - Instrument critical paths (save_fact, retrieve_relevant_facts).

- Alerts (minimal):
  - pipelines down (HTTP non-200) — Pager or Slack.
  - DB connection errors > 5/min.
  - Redis PING failure.
  - Qdrant unhealthy or search error rate spike.

Secrets and security

- Local: .env for convenience. Use ephemeral dev keys where possible.
- CI: store secrets in GitHub Secrets and limit access to deploy job.
- Prod: use managed secret store; rotate creds regularly.
- Network: restrict DB access to app network / internal VPC; enable TLS for DB and service communications in prod.
- Redis: enable AUTH in staging/prod; avoid using DB 0 for shared environments.

Health checks and startup order

- docker-compose.service depends_on is not a readiness gate — use healthcheck and retry logic in app startup.
- Recommended order: postgres -> redis -> qdrant -> pipelines. Pipelines should retry DB connections with exponential backoff.

Rollback and recovery

- Rollback: redeploy previous image tag (commit SHA). Keep at least 3 recent images.
- DB schema: use migrations and backward-compatible changes. For destructive migrations, prepare fallback export.
- Backups: schedule Postgres daily snapshots and longer retention for critical data.

Runbook (quick playbook)

1. Container fails to start:
   - Check logs: docker compose logs pipelines
   - Validate env: ensure DATABASE_URL, REDIS_URL, QDRANT_URL set
2. Postgres down / connection errors:
   - docker compose logs postgres
   - docker compose exec postgres pg_isready -U ${POSTGRES_USER}
   - If init scripts missing: check volume state and /docker-entrypoint-initdb.d
3. Redis ping failing:
   - docker compose exec redis redis-cli ping
4. Qdrant issues:
   - curl http://localhost:6333/collections
   - If collection missing: call ensure_collection via app or create via API
5. Smoke test:
   - curl http://localhost:9099/health
   - Run short integration: save_fact -> retrieve_relevant_facts

Handoff-ready outputs

- CI pipeline YAML templates (PR checks, release job)
- .env.example (already present) and env key mapping
- Healthcheck definitions for Compose and K8s readiness/liveness
- Minimal runbook steps (this note)
- Observability checklist (metrics + alerts)

Risks / tradeoffs

- Simplicity vs production-hardening: Compose is great for dev and staging but lacks advanced orchestration for high availability.
- Cost: managed DBs cost more but reduce operational toil and improve reliability.
- Qdrant: self-hosting is cheap for dev; consider managed Qdrant for production reliability.

Next steps / actionable todos

- Add GitHub Actions workflow templates to repo (.github/workflows/ci.yml, release.yml).
- Implement Prometheus metrics in pipelines and export basic app metrics.
- Register mws_client.close() on FastAPI shutdown (code TODO).
- Harden .env.example and document secret handling in [[06-Security]].

> [!success]
> DevOps hub saved. Edit and split into child notes if you want separate CI, observability, or runbook pages.
