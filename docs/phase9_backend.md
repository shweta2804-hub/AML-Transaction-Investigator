# Phase 9 — FastAPI Backend

> Synthetic data. Dashboard values are real PostgreSQL counts. AML flags are decision support, not proof.

## Stack
FastAPI 0.115.6, Uvicorn 0.32.1, Pydantic 2.9.2, SQLAlchemy 2.0, PostgreSQL 16, PyJWT 2.9, passlib[bcrypt]. Image `aml-py9` (FROM `aml-py8`). CPU-only, local-first.

## Layout
- `app/main.py` — app, CORS, routers, `/health`.
- `app/core/{config,security,models}.py` — env config, bcrypt+JWT, `User` model (shares Phase 7 `Base`).
- `app/api/{deps,auth,dashboard,transactions,investigations}.py` — routers + dependencies.
- `app/services/{dashboard,transactions,investigations}.py` — DB access & orchestration.
- `app/schemas/api.py` — request/response models.
- `alembic/versions/0002_users.py` — users table (additive; existing tables untouched).
- `scripts/seed_admin.py` — idempotent admin seeding (env `ADMIN_EMAIL`/`ADMIN_PASSWORD`).

## Auth & RBAC
- `POST /auth/login` (public) → JWT access token (HS256, `JWT_SECRET`, 60 min). No refresh tokens (single short-lived token; re-login on expiry).
- `GET /auth/me`, `GET /auth/admin-only` (RBAC demo).
- Passwords bcrypt-hashed; never plaintext; no default creds in code.
- `get_current_user` validates token + active user; `require_role(...)` enforces roles (analyst/admin).

## Data access
- Read endpoints use a READ-ONLY connection (`SET TRANSACTION READ ONLY`); writes (notes, investigation status) use the controlled session.
- All queries parameterized (SQLAlchemy bound params); indexed + paginated; no full-table loads; `labels` never queried.

## Investigation integration
- `POST /investigations` validates txn, locks the txn row (serializes concurrent duplicates), returns an existing active investigation or creates a `running` one, and schedules `run_investigation` (Phase 8, `persist=False`) via **BackgroundTasks**. The task updates status to `completed`/`failed` and appends audit events (created, verification, report, errors). No investigation logic is reimplemented. No Redis/Celery.

## Migrations
`0001_initial` (Phase 7) + `0002_users` (Phase 9). Reversible. Applied to `aml` and `aml_test`.

## Run
```
docker compose up -d            # db + api + frontend
python scripts/seed_admin.py    # one-time admin (env ADMIN_EMAIL/ADMIN_PASSWORD)
```
API on host `:8001` (internal `api:8000`); frontend on `:8080` (nginx proxies `/api`→api).

## Tests
`tests/test_api.py` — 9 passed on isolated `aml_test` (login/bad/422, /me 401, RBAC 403, dashboard, pagination, txn+risk present/absent/404, investigation lifecycle+report+notes+404, duplicate-active). Prod `aml` never touched by tests.

## Known limitations
- No per-user investigation ownership in schema (RBAC only).
- BackgroundTasks (single-process) — fine for local; a real queue would be needed for high concurrency.
- `aml_test` is shared between Phase 8 and API tests (each recreates its schema per run).