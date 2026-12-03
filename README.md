# AML Transaction Investigator

A portfolio-grade, end-to-end system for investigating anti-money-laundering (AML) risk in a large synthetic transaction dataset (5,078,345 transactions across 518,581 accounts). It pairs reproducible ML pipelines with a PostgreSQL data layer, a multi-agent investigation workflow, and a secured API + React frontend — all deployable with Docker Compose.

## Capabilities
- **Data validation & ingestion** (Phases 1, 7): reproducible checks; 5M+ rows loaded into PostgreSQL 16 with validated schema.
- **Modeling** (Phases 2–6): feature engineering, model training, graph (GraphSAGE) and anomaly signals; **735,211** transactions scored (14.48% coverage). Historical scores are immutable.
- **Multi-agent investigation** (Phase 8): deterministic LangGraph orchestrator + 6 read-only workers producing an evidence-backed report per transaction.
- **API & frontend** (Phase 9): FastAPI (JWT auth, analyst/admin RBAC) + React/Vite SPA.
- **Hardening & deployment** (Phase 10): health-checked Compose stack, security/performance/deployment audits.

## Architecture
```
React (nginx :8080)  ->  FastAPI (:8001)  ->  PostgreSQL 16 (:5433)
                              |
                     Phase 8 agents (read-only) + controlled persistence
```

## Quick start
```bash
cp .env.example .env          # set JWT_SECRET, ADMIN_EMAIL, ADMIN_PASSWORD, DB creds
docker compose up -d          # db + api + frontend (all health-checked)
docker compose ps             # expect all "healthy"
# apply migrations on a fresh DB:
docker run --rm -v "$PWD:/app" -w /app -e POSTGRES_HOST=host.docker.internal \
  -e POSTGRES_PORT=5433 -e POSTGRES_USER=$POSTGRES_USER -e POSTGRES_PASSWORD=$POSTGRES_PASSWORD \
  -e POSTGRES_DB=$POSTGRES_DB aml-py9 alembic upgrade head
```
- Frontend: http://localhost:8080
- API docs: http://localhost:8001/docs

## Key endpoints
`POST /auth/login`, `GET /auth/me`, `GET /auth/admin-only` (admin), `GET /dashboard`,
`GET /transactions`, `GET /transactions/{id}`, `GET /transactions/{id}/risk`,
`POST /investigations`, `GET /investigations/{id}`, `.../events`, `.../report`.

## Testing
```bash
docker run --rm -v "$PWD:/app" -w /app -e PYTHONPATH=/app -e POSTGRES_DB=aml_test \
  -e POSTGRES_HOST=host.docker.internal -e POSTGRES_PORT=5433 \
  -e POSTGRES_USER=aml_user -e POSTGRES_PASSWORD=aml_local_dev_pw aml-py9 \
  python -m pytest -q tests/test_api.py tests/test_phase8.py
```

## Documentation
- `PROJECT_LEARNING_LOG.md` — phase-by-phase log.
- `docs/phase9_*.md`, `docs/phase10_hardening.md` — backend/frontend/API/hardening.
- `reports/phase10/` — security, performance, deployment, integration audits.

## Notes
- Labels are isolated from operational APIs and agents (no operational reference).
- Single-host, single-process design intended for demonstration; not HA.
- No security certification or penetration test is claimed.