# Phase 7 — PostgreSQL Integration

> Synthetic data (IBM AML-Data HI-Small). Row counts describe the local synthetic dataset only.

## Goal
Connect the existing AML pipeline to a persistent, local-first PostgreSQL relational store
using Docker Compose — reproducible, cloud-provider-independent, free-tier.

## Architecture
```
Phase 1 Parquet (accounts, transactions, labels)  ┐
Phase 6 transaction_scores.parquet (test split)    ┘
        │  chunked, idempotent upsert (ON CONFLICT DO NOTHING)
        ▼
PostgreSQL 16  ──  aml (operational)  /  aml_test (isolated tests)
```
- Raw CSV is NEVER loaded into PostgreSQL (per `reports/database_strategy.md`); only validated
  Phase 1 Parquet + Phase 6 scores are loaded.

## Schema (normalized, FK-safe)
| Table | PK | Key columns | Notes |
|---|---|---|---|
| `accounts` | `account_id` (21) | bank_id, account_number, bank_name, entity_id, entity_name | UNIQUE(bank_id, account_number) |
| `transactions` | `txn_id` (20) | timestamp, from/to bank+account, from/to_account_id (FK→accounts), amounts, currencies, payment_format, is_duplicate, dataset_version | **no label** |
| `transaction_risk_scores` | `txn_id` (FK→transactions) | xgb, graph, anom_norm, hybrid_score, category, main_signal, explanation, model_version | **no label (y)** |
| `labels` | `txn_id` (FK→transactions) | is_laundering | offline eval only, kept separate |
| `investigations` | `investigation_id` (uuid) | txn_id (FK), status, priority, analyst_notes, created_at, updated_at | case management |
| `investigation_events` | `event_id` (uuid) | investigation_id (FK), event_type, event_details (jsonb), created_at | audit history |

Composite account identity preserved: `account_id = 'acct_' + sha256(bank_id|account_number)`
(reuses `scripts/aml_pipeline.make_account_id`). 100% of transaction accounts resolve to
`accounts` (verified 0 orphans). Labels are excluded from operational/risk tables.

## Infrastructure
- `docker-compose.yml` — `postgres:16-alpine`, named volume `aml_pgdata`, healthcheck, env-driven.
- `.env.example` — placeholders only; real `.env` is gitignored.
- `db/` — `config.py` (env + tiny .env loader), `connection.py` (pooled engine, `session_scope`),
  `models.py` (SQLAlchemy 2.0).
- `alembic/` — `0001_initial` migration (tables + documented indexes).
- `scripts/Dockerfile.phase7` (FROM aml-py5 + psycopg2/SQLAlchemy/alembic), `requirements_phase7.txt`.

## Indexes (each justified)
- `transactions(timestamp)` — chronological/time-window queries.
- `transactions(from_account_id)`, `transactions(to_account_id)` — account lookups.
- `transactions(from_account_id, timestamp)`, `(to_account_id, timestamp)` — account timeline (filter+sort).
- `transaction_risk_scores(category)` — risk-band filtering.
- `transaction_risk_scores(hybrid_score)` — top-K ranking.
- `investigations(status)`, `investigations(txn_id)` — queue views, txn→case link.
- `investigation_events(investigation_id)` — per-case audit timeline.
- `accounts` uniqueness covered by UNIQUE(bank_id, account_number).

## Ingestion (`scripts/ingest_phase7.py`)
- Order: accounts → transactions → risk scores → labels (FK-safe).
- Batched Parquet reads (`iter_batches`, 20k), commit every 400k rows — bounded memory.
- Idempotent: `INSERT ... ON CONFLICT (pk) DO NOTHING`; reruns insert 0 rows.
- Risk aligned by `txn_id`; no model retrained.
- Logs inserted/skipped; writes `reports/phase7/ingestion_summary.json`.

## Validation (`scripts/validate_phase7.py` → `reports/phase7/`)
Status **PASS**. Source vs DB (inserted/skipped):
| Table | Source | DB | Inserted | Skipped |
|---|---|---|---|---|
| accounts | 518,581 | 518,581 | 518,581 | 0 |
| transactions | 5,078,345 | 5,078,345 | 5,078,345 | 0 |
| transaction_risk_scores | 735,211 | 735,211 | 735,211 | 0 |
| labels | 5,078,345 | 5,078,345 | 5,078,345 | 0 |

- Duplicates flagged (kept): 9 transactions; 0 duplicate accounts.
- Nulls/invalid: 0 across key columns; 0 out-of-set risk categories.
- Referential integrity: 0 orphans (from/to account, risk, labels).
- Risk consistency vs Phase 6: 735,211 checked, **0 mismatches**, 0 missing.

## Tests (`tests/test_phase7.py`) — 10 passed
Connectivity, schema creation, account/transaction uniqueness, FK integrity, risk uniqueness +
txn reference, investigation + event history, batch idempotent ingestion, invalid-record
rejection, risk consistency vs artifact. Tests run against the isolated `aml_test` DB
(created/dropped per run); the operational `aml` DB is never touched by tests.

## Reproduce
```
# 1. start DB (host port 5433 to avoid the default 5432 conflict)
docker compose up -d
# 2. build runner image
docker build -f scripts/Dockerfile.phase7 -t aml-py7 .
# 3. migrate (host.docker.internal reaches the host-published port)
docker run --rm -v "$PWD:/app" -w /app -e PYTHONPATH=/app \
  -e POSTGRES_HOST=host.docker.internal -e POSTGRES_PORT=5433 \
  -e POSTGRES_USER=aml_user -e POSTGRES_PASSWORD=aml_local_dev_pw -e POSTGRES_DB=aml \
  aml-py7 alembic upgrade head
# 4. ingest
docker run --rm -v "$PWD:/app" -w /app -e PYTHONPATH=/app \
  -e POSTGRES_HOST=host.docker.internal -e POSTGRES_PORT=5433 \
  -e POSTGRES_USER=aml_user -e POSTGRES_PASSWORD=aml_local_dev_pw -e POSTGRES_DB=aml \
  aml-py7 python scripts/ingest_phase7.py
# 5. validate + test
docker run --rm -v "$PWD:/app" -w /app -e PYTHONPATH=/app \
  -e POSTGRES_HOST=host.docker.internal -e POSTGRES_PORT=5433 \
  -e POSTGRES_USER=aml_user -e POSTGRES_PASSWORD=aml_local_dev_pw -e POSTGRES_DB=aml \
  aml-py7 python scripts/validate_phase7.py
docker run --rm -v "$PWD:/app" -w /app -e PYTHONPATH=/app \
  -e POSTGRES_HOST=host.docker.internal -e POSTGRES_PORT=5433 \
  -e POSTGRES_USER=aml_user -e POSTGRES_PASSWORD=aml_local_dev_pw -e POSTGRES_DB=aml \
  aml-py7 python -m pytest -q tests/test_phase7.py
```

## Notes / limitations
- Dataset is synthetic; counts are not real-world AML figures.
- Host 5432 was occupied by an unrelated container, so this stack publishes 5433 (configurable via `.env`).
- Ingestion runtime ~31 min (5M-row upserts) on the 7.6 GiB / 8-CPU environment.
- No Phase 8 work started; Phase 2–6 models/artifacts unchanged.