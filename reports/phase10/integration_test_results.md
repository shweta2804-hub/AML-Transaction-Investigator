# Phase 10 — Integration Test Results (live stack, 2026-12-03)

Stack: `docker compose` (db:5433, api:8001, frontend:8080), prod `aml` (5,078,345 txns). API exercised directly and via edge routes. All results below are actual observed responses.

## Workflow A — Transaction exploration  ✅
- Login (admin) → 200, JWT 180 chars.
- `GET /dashboard` → total_transactions=5,078,345, coverage=14.4774%.
- `GET /transactions?limit=5` → 5 items, total=5,078,345.
- `GET /transactions/{txn}` → has_risk=True, category=High (scored example `txn_e1f2eebc4e2fd08e`).
- `GET /transactions/{txn}/risk` → available=True.

## Workflow B — Investigation  ✅
- `POST /investigations {txn_id}` → 201, `investigation_id`, status=running.
- Poll `GET /investigations/{id}` → status=completed.
- `GET /investigations/{id}/events` → 3 events: `investigation_created`, `evidence_verification`, `report_generated`.
- `GET /investigations/{id}/report` → `report.conclusion` present (analyst-review language, not a criminal determination).

## Workflow C — Unscored transaction  ✅
- Unscored txn `txn_c45606a839015ce1` (from DB LEFT JOIN).
- `GET /transactions/{txn}` → has_risk_score=False, risk.available empty (UI shows unavailable).
- `POST /investigations` → completes; **no artificial risk score produced**.
- Report text matches limitation language (no stored score / not scored).

## Workflow D — Auth & authorization  ✅
- Invalid login → 401.
- Valid analyst login → 200, role=analyst.
- Analyst → `GET /auth/admin-only` → **403**.
- Admin → `GET /auth/admin-only` → 200.
- Missing token → 401; invalid token → 401.

## Workflow E — Database & persistence  ✅
- `docker compose restart api frontend` → both healthy.
- `alembic_version` = `0002_users` (consistent).
- `investigations`=5, `investigation_events`=15 persisted across restart.
- `GET /investigations` after restart → items list returned.
- `GET /dashboard` after restart → 5,078,345 txns (data intact).

## Automated suites (Docker)
- `tests/test_api.py` + `tests/test_phase8.py`: **22 passed**.
- `tests/test_phase7.py`: **10 passed**.
- `tests/test_phase6.py`: **7 passed**.

## Notes
- Create-investigation response uses `investigation_id` (not `id`); list is `{items:[...]}`.
- Search items expose `has_risk_score`/`category` (detail/risk endpoints expose `risk.available`).
- Analyst user `analyst@aml.local` created for the 403 test (dev only).