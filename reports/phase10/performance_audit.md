# Phase 10 — Performance Audit (actual measurements)

Environment: Docker Desktop, 8 CPU, ~7.6 GiB, PostgreSQL 16.15, prod `aml` (5.08M txns). Timings via `time.perf_counter` (single run, includes cold connection warmup on first call).

| Operation | Time |
|---|---|
| Dashboard aggregates | 318 ms |
| Transaction search (limit 50, offset 0) | 192 ms |
| Transaction detail (scored) | 20 ms |
| Investigation (Phase 8, no persist) | 66 ms |

## Query/index review
- Dashboard uses `count(*)` + `GROUP BY` (category, status) — indexed; no full row loads.
- Transaction search filters on `amount_paid`, `payment_currency`, `timestamp`, `from/to_account_id` (all indexed) with `LIMIT/OFFSET`.
- Detail/risk are PK lookups.
- Investigation reads bounded by `timestamp < target` with `LIMIT`.

## Frontend bundle
`vite build`: ~177 kB JS (gzip 57 kB) + 2.4 kB CSS — reasonable.

## Memory / scaling
- No operation loads the 5M-row table into memory; all paginated/bounded.
- Single-process BackgroundTasks is adequate for local demo (investigation ~66 ms). No Redis/Celery needed (no measured queue bottleneck).

## Conclusion
Performance is acceptable for a portfolio demo. No premature optimization or extra services warranted.