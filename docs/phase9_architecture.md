# Phase 9 — FastAPI Backend + React Frontend (Architecture Review)

> **Status: ARCHITECTURE / PLAN ONLY — no implementation until approved.**
> Synthetic data. All metrics are real DB counts; no fabricated values. AML flags are decision support, not proof.

## 1. Inspected existing interfaces (ground truth)

- **Orchestrator:** `app/agents/orchestrator.py::run_investigation(txn_id, as_of=None, test=False, client=None, persist=True) -> InvestigationState` — **synchronous**, read-only graph + controlled persist; sets `state.investigation_id` when `persist=True` and `termination=="ok"`.
- **State:** `app/schemas/phase8.py::InvestigationState` (txn_id, as_of, transaction, risk, graph, patterns, evidence, verification, report, errors, rework, termination, investigation_id).
- **Persistence:** `app/agents/persist.py::persist_investigation(state, test=False) -> str` (writes `investigations` + `investigation_events` only).
- **DB models (`db/models.py`):** `accounts`, `transactions`, `transaction_risk_scores`, `labels`(offline), `investigations(investigation_id, txn_id, status, priority, analyst_notes, created_at, updated_at)`, `investigation_events(event_id, investigation_id, event_type, event_details jsonb, created_at)`.
  - **No `users` table and no `user_id`/owner column on `investigations`** → per-user ownership is NOT supported by the schema; RBAC is role-only (analyst/admin). Do not invent ownership.
- **Read-only access:** `app/agents/db_readonly.py::readonly_connection(test)` (`SET TRANSACTION READ ONLY`).
- **Infra:** `docker-compose.yml` currently only `db` (postgres:16-alpine, volume `aml_pgdata`, host 5433). `.env.example` has DB + LLM placeholders. `.gitignore` excludes `.env`, data, models, parquet, venvs. No FastAPI/React deps exist. Host has no Node guarantee → build frontend in Docker.

## 2. Module design (refined)

### A. AuthN/AuthZ
- **`users` table (new, migration 0002):** `user_id uuid PK, username unique, email, password_hash, role ('analyst'|'admin'), is_active, created_at`. Passwords hashed with **bcrypt** (passlib). Never plaintext.
- **JWT access tokens** (HS256, `JWT_SECRET` from env, ~60 min expiry). Login `POST /auth/login` (JSON) → `{access_token, token_type, role, username}`. `GET /auth/me` returns current user.
- **Refresh tokens: NOT needed** for this local portfolio app — single short-lived access token; analyst re-logs on expiry. (Justified: no multi-device/persistent-session requirement; avoids token-store/Redis.)
- **RBAC dependency** `require_role(...)` protects endpoints. Admin-only: user management. Analyst+admin: dashboard, explorer, investigations.
- Seed an initial admin via `scripts/seed_admin.py` (env `ADMIN_USERNAME`/`ADMIN_PASSWORD`, bcrypt-hashed).

### B. Dashboard (`GET /dashboard`)
Real SQL aggregates (labeled actual vs coverage): total transactions, # with stored risk score + coverage %, category distribution, investigations by status (open/completed/failed), recent investigations (limit 10), high-risk sample (top-K by hybrid_score). Explicitly states scores cover a subset (735,211 / 5,078,345 ≈ 14.5%).

### C. Transaction explorer
- `GET /transactions/{txn_id}` exact (indexed PK).
- `GET /transactions?amount_min&amount_max&currency&from_ts&to_ts&from_account&to_account&limit&offset` — indexed, paginated, bounded.
- Returns transaction + sender/receiver account + `has_risk_score` + (score/category if present). **Never touches `labels`.**

### D. Risk analysis
- `GET /transactions/{txn_id}/risk` → stored `hybrid_score, category, xgb, graph, anom_norm, main_signal, model_version`; **404/unavailable** state if none (no replacement score).

### E. Investigation management (wraps Phase 8; no reimplementation)
- `POST /investigations {txn_id}` → validate txn exists (404 if not); **duplicate guard**: if an investigation for txn with status in (open, completed) exists, return it (200) or 409 (configurable) — prevents duplicate runs. Runs `run_investigation` via **FastAPI BackgroundTasks** (off the request thread), persists via existing layer, returns `investigation_id` + `status`.
- `GET /investigations` (paginated), `GET /investigations/{id}` (status + report + findings summary), `GET /investigations/{id}/events` (audit), `PATCH /investigations/{id}/notes` (analyst_notes; admin/analyst).
- **BackgroundTasks sufficient** (investigation ≈1s, read-only + short write). No Redis/Celery (no queue/throughput requirement). Failures persist `status=failed` + error event (no misleading completed record).

### F. Reports
- `GET /investigations/{id}/report` → structured report from the `report_generated` event (facts / model signals / network / patterns / hypotheses / limitations / conclusion), with disclaimer.

## 3. API surface (methods, auth, schemas, errors)
| Method | URL | Auth | Request | Response | Errors |
|---|---|---|---|---|---|
| POST | `/auth/login` | none | `{username,password}` | `{access_token,token_type,role,username}` | 401 |
| GET | `/auth/me` | user | — | user | 401 |
| GET | `/dashboard` | user | — | metrics | 401 |
| GET | `/transactions/{txn_id}` | user | — | txn+accounts+risk flag | 401,404 |
| GET | `/transactions` | user | filters+page | `{items,total,limit,offset}` | 401,422 |
| GET | `/transactions/{txn_id}/risk` | user | — | risk or unavailable | 401,404 |
| POST | `/investigations` | user | `{txn_id}` | `{investigation_id,status}` | 401,404,409,422 |
| GET | `/investigations` | user | page | list | 401 |
| GET | `/investigations/{id}` | user | — | status+summary | 401,404 |
| GET | `/investigations/{id}/events` | user | — | events | 401,404 |
| PATCH | `/investigations/{id}/notes` | user | `{notes}` | updated | 401,404,422 |
| GET | `/investigations/{id}/report` | user | — | report | 401,404 |
| POST/GET/DELETE | `/admin/users` | admin | user CRUD | users | 401,403 |

Consistent envelope; HTTP codes: 200/201/400/401/403/404/409/422/500. All DB access parameterized (ORM); no raw string SQL.

## 4. LangGraph integration
Backend imports `run_investigation` (unchanged). Validates txn, duplicate-guards, runs in BackgroundTasks, persists via existing controlled layer, returns id. No new investigation engine. Failures → `status=failed` + error event.

## 5. Frontend (React + Vite + TS)
Pages: Login, Dashboard, Transaction Explorer, Transaction Details, Investigation Workspace (start + live status), Investigation History, Investigation Report, Profile. Sidebar nav, responsive tables w/ pagination, risk badges (Low/Medium/High/Critical), loading/empty/error states, form validation, accessible controls. API client (fetch/axios) with JWT header; `VITE_API_BASE`. Real backend data only. Multi-stage Docker: `node` build → `nginx` serve with `/api` proxy to `api:8000`.

## 6. Security & integrity
bcrypt hashing; JWT verify; RBAC; CORS restricted to frontend origin; Pydantic input validation; secure error bodies (no stack/creds); `.env` gitignored; labels never exposed; workers read-only; controlled persistence preserved; no secrets/prompts in responses. No per-user ownership (schema lacks it) — documented, not invented.

## 7. Docker/Compose
Services: `db` (unchanged volume `aml_pgdata`, host 5433), `api` (image `aml-py9` FROM `aml-py8` + fastapi/uvicorn/passlib[bcrypt]/pyjwt; connects `db:5432` internal; healthcheck `/health`), `frontend` (nginx serving built SPA, proxy `/api`→`api`). `depends_on: db healthy`. **Redis omitted** (no verified need). Existing DB volume untouched.

## 8. Testing plan
Backend (pytest + `TestClient`, isolated `aml_test`): auth login/401, RBAC 403, txn search/detail, risk present/absent, investigation create + duplicate guard, retrieval, failure handling, validation 422, DB isolation. Frontend (Vitest): page render, auth flow, search, loading/empty/error, risk display, investigation create, report render. Integration: compose up, React→API→PG, API→orchestrator, persistence, audit events.

## 9. Performance
Pagination + existing indexes; aggregates via SQL (no full loads); joins to avoid N+1; bounded `LIMIT`; no duplicate investigation execution; reasonable payloads; no extra services.

## 10. Files to create / modify (on approval)
**Create:** `docs/phase9_architecture.md` (this), `app/core/{config,security}.py`, `app/api/{deps,auth,router}.py`, `app/schemas/api.py`, `app/services/{dashboard,transactions,investigations}.py`, `alembic/versions/0002_users.py`, `scripts/{Dockerfile.api,requirements_api.txt,seed_admin.py}`, `frontend/*` (Vite/TS app), `tests/test_api.py`, frontend tests.
**Modify (additive):** `docker-compose.yml` (api, frontend), `.env.example` (JWT/ADMIN/VITE), `PROJECT_LEARNING_LOG.md` (Task 20, after approval). **No Phase 1–8 code/artifacts/DB data changed.**

## 11. Dependencies & resources
Backend: `fastapi`, `uvicorn[standard]`, `passlib[bcrypt]`, `pyjwt` (pure-Python, light). Frontend: node build stage (Docker), nginx runtime. CPU-only; image `aml-py9` FROM `aml-py8`. No GPU, no paid APIs, no model downloads.

## 12. Risks / limitations / open questions
- No `users`/owner in schema → migration 0002 adds `users`; RBAC only (no per-user ownership).
- BackgroundTasks vs queue: BackgroundTasks chosen (no Redis/Celery).
- Refresh tokens omitted (justified).
- Node not on host → Docker multi-stage build.
- **Open questions:** (a) approve migration 0002 `users` + seed admin? (b) duplicate investigation policy = return existing (200) vs 409? (c) refresh tokens = no (recommended)? (d) any ownership requirement beyond roles?

## 13. Ordered implementation tasks (small)
1. Deps + `Dockerfile.api` + `requirements_api.txt`; build `aml-py9`.
2. Migration 0002 `users` + `seed_admin.py`.
3. `core/config`, `core/security` (bcrypt + JWT), `api/deps` (RBAC).
4. `api/auth` + `schemas/api`.
5. `services/dashboard` + `services/transactions` (+ risk) endpoints.
6. `services/investigations` (wrap `run_investigation`, duplicate guard, notes, events, report).
7. Frontend scaffold (Vite/TS), API client, auth, pages.
8. Compose (api, frontend) + healthchecks + CORS.
9. Backend + frontend + integration tests on `aml_test`.
10. Docs + learning log; **no commit/push**.

---
**STOP — awaiting approval of this design before any implementation.**